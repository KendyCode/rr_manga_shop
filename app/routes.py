from functools import wraps
from flask import render_template, url_for, flash, redirect, request, abort
from app import app, db
from app.forms import RegistrationForm, LoginForm, MangaForm, AuthorForm
from app.models import User, Manga, Author, WishlistItem, CartItem
from flask_login import login_user, current_user, logout_user, login_required

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

# --- PUBLIC ROUTES ---
@app.route("/")
@app.route("/home")
def index():
    mangas = Manga.query.all()
    return render_template('index.html', mangas=mangas)

@app.route("/manga/<int:manga_id>")
def manga_details(manga_id):
    manga = Manga.query.get_or_404(manga_id)
    return render_template('manga_details.html', manga=manga)

# --- AUTH ROUTES ---
@app.route("/register", methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(username=form.username.data, email=form.email.data)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Votre compte a été créé ! Vous pouvez maintenant vous connecter', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', title='S\'inscrire', form=form)

@app.route("/login", methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember.data)
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('index'))
        else:
            flash('Échec de la connexion. Veuillez vérifier l\'email et le mot de passe', 'danger')
    return render_template('login.html', title='Se connecter', form=form)

@app.route("/logout")
def logout():
    logout_user()
    return redirect(url_for('index'))

# --- USER ROUTES (CART & WISHLIST) ---
@app.route("/cart")
@login_required
def cart():
    items = current_user.cart_items
    total = sum(item.manga.price * item.quantity for item in items)
    return render_template('cart.html', items=items, total=total)

@app.route("/cart/add/<int:manga_id>")
@login_required
def add_to_cart(manga_id):
    manga = Manga.query.get_or_404(manga_id)
    cart_item = CartItem.query.filter_by(user_id=current_user.id, manga_id=manga.id).first()
    if cart_item:
        cart_item.quantity += 1
    else:
        cart_item = CartItem(user_id=current_user.id, manga_id=manga.id)
        db.session.add(cart_item)
    db.session.commit()
    flash(f'{manga.title} a été ajouté à votre panier!', 'success')
    return redirect(request.referrer or url_for('index'))

@app.route("/cart/remove/<int:item_id>")
@login_required
def remove_from_cart(item_id):
    cart_item = CartItem.query.get_or_404(item_id)
    if cart_item.user_id == current_user.id:
        db.session.delete(cart_item)
        db.session.commit()
        flash('Article supprimé du panier.', 'info')
    return redirect(url_for('cart'))

@app.route("/wishlist")
@login_required
def wishlist():
    items = current_user.wishlist
    return render_template('wishlist.html', items=items)

@app.route("/wishlist/add/<int:manga_id>")
@login_required
def add_to_wishlist(manga_id):
    manga = Manga.query.get_or_404(manga_id)
    item = WishlistItem.query.filter_by(user_id=current_user.id, manga_id=manga.id).first()
    if not item:
        new_item = WishlistItem(user_id=current_user.id, manga_id=manga.id)
        db.session.add(new_item)
        db.session.commit()
        flash(f'{manga.title} ajouté à votre liste de souhaits!', 'success')
    else:
        flash('Ce manga est déjà dans votre liste de souhaits.', 'info')
    return redirect(request.referrer or url_for('index'))

@app.route("/wishlist/remove/<int:item_id>")
@login_required
def remove_from_wishlist(item_id):
    item = WishlistItem.query.get_or_404(item_id)
    if item.user_id == current_user.id:
        db.session.delete(item)
        db.session.commit()
        flash('Manga retiré de la liste de souhaits.', 'info')
    return redirect(url_for('wishlist'))

# --- ADMIN ROUTES ---
@app.route("/admin/dashboard")
@login_required
@admin_required
def admin_dashboard():
    mangas = Manga.query.all()
    authors = Author.query.all()
    return render_template('admin/dashboard.html', mangas=mangas, authors=authors)

@app.route("/admin/author/add", methods=['GET', 'POST'])
@login_required
@admin_required
def admin_add_author():
    form = AuthorForm()
    if form.validate_on_submit():
        author = Author(name=form.name.data, bio=form.bio.data)
        db.session.add(author)
        db.session.commit()
        flash('Auteur ajouté avec succès.', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin/author_form.html', form=form, title='Ajouter un Auteur')

@app.route("/admin/author/edit/<int:author_id>", methods=['GET', 'POST'])
@login_required
@admin_required
def admin_edit_author(author_id):
    author = Author.query.get_or_404(author_id)
    form = AuthorForm(obj=author)
    if form.validate_on_submit():
        form.populate_obj(author)
        db.session.commit()
        flash('Auteur mis à jour.', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin/author_form.html', form=form, title='Modifier l\'Auteur')

@app.route("/admin/author/delete/<int:author_id>", methods=['POST'])
@login_required
@admin_required
def admin_delete_author(author_id):
    author = Author.query.get_or_404(author_id)
    db.session.delete(author)
    db.session.commit()
    flash('Auteur supprimé.', 'info')
    return redirect(url_for('admin_dashboard'))

@app.route("/admin/manga/add", methods=['GET', 'POST'])
@login_required
@admin_required
def admin_add_manga():
    form = MangaForm()
    form.author_id.choices = [(a.id, a.name) for a in Author.query.all()]
    if form.validate_on_submit():
        manga = Manga(
            title=form.title.data,
            description=form.description.data,
            price=form.price.data,
            stock=form.stock.data,
            cover_url=form.cover_url.data,
            author_id=form.author_id.data
        )
        db.session.add(manga)
        db.session.commit()
        flash('Manga ajouté avec succès.', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin/manga_form.html', form=form, title='Ajouter un Manga')

@app.route("/admin/manga/edit/<int:manga_id>", methods=['GET', 'POST'])
@login_required
@admin_required
def admin_edit_manga(manga_id):
    manga = Manga.query.get_or_404(manga_id)
    form = MangaForm(obj=manga)
    form.author_id.choices = [(a.id, a.name) for a in Author.query.all()]
    if form.validate_on_submit():
        form.populate_obj(manga)
        db.session.commit()
        flash('Manga mis à jour.', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin/manga_form.html', form=form, title='Modifier le Manga')

@app.route("/admin/manga/delete/<int:manga_id>", methods=['POST'])
@login_required
@admin_required
def admin_delete_manga(manga_id):
    manga = Manga.query.get_or_404(manga_id)
    db.session.delete(manga)
    db.session.commit()
    flash('Manga supprimé.', 'info')
    return redirect(url_for('admin_dashboard'))
