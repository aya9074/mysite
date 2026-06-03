from flask import Flask, render_template, request, redirect, url_for, flash, session
from database import db, Link, GalleryImage, SiteSetting
import os
from werkzeug.utils import secure_filename
from functools import wraps

app = Flask(__name__)
app.secret_key = 'supersecretkey-change-this'

# Настройки
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///mysite.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/images/gallery'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

db.init_app(app)

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated

# Создаём таблицы
with app.app_context():
    db.create_all()
    if not SiteSetting.query.filter_by(key='site_title').first():
        db.session.add(SiteSetting(key='site_title', value='✨ Princess Avrora ✨'))
    if not SiteSetting.query.filter_by(key='site_subtitle').first():
        db.session.add(SiteSetting(key='site_subtitle', value='твой проводник в мир красоты и вдохновения'))
    if not SiteSetting.query.filter_by(key='admin_password').first():
        db.session.add(SiteSetting(key='admin_password', value='admin123'))
    db.session.commit()

@app.route('/')
def index():
    links = Link.query.order_by(Link.order).all()
    images = GalleryImage.query.order_by(GalleryImage.order).all()
    site_title = SiteSetting.query.filter_by(key='site_title').first().value
    site_subtitle = SiteSetting.query.filter_by(key='site_subtitle').first().value
    return render_template('index.html', 
                         links=links, 
                         images=images,
                         site_title=site_title,
                         site_subtitle=site_subtitle)

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        password = request.form.get('password')
        admin_pass = SiteSetting.query.filter_by(key='admin_password').first().value
        if password == admin_pass:
            session['admin_logged_in'] = True
            flash('Вход выполнен!', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Неверный пароль!', 'danger')
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    flash('Вы вышли из админки', 'info')
    return redirect(url_for('index'))

@app.route('/admin')
@admin_required
def admin_dashboard():
    links = Link.query.order_by(Link.order).all()
    images = GalleryImage.query.order_by(GalleryImage.order).all()
    site_title = SiteSetting.query.filter_by(key='site_title').first().value
    site_subtitle = SiteSetting.query.filter_by(key='site_subtitle').first().value
    return render_template('admin_dashboard.html', 
                         links=links, 
                         images=images,
                         site_title=site_title,
                         site_subtitle=site_subtitle)

@app.route('/admin/link/add', methods=['POST'])
@admin_required
def add_link():
    title = request.form.get('title')
    url = request.form.get('url')
    icon = request.form.get('icon', 'fab fa-link')
    order = Link.query.count()
    link = Link(title=title, url=url, icon=icon, order=order)
    db.session.add(link)
    db.session.commit()
    flash('Ссылка добавлена!', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/link/delete/<int:id>')
@admin_required
def delete_link(id):
    link = Link.query.get_or_404(id)
    db.session.delete(link)
    db.session.commit()
    flash('Ссылка удалена!', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/link/edit/<int:id>', methods=['POST'])
@admin_required
def edit_link(id):
    link = Link.query.get_or_404(id)
    link.title = request.form.get('title')
    link.url = request.form.get('url')
    link.icon = request.form.get('icon')
    db.session.commit()
    flash('Ссылка обновлена!', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/image/upload', methods=['POST'])
@admin_required
def upload_image():
    if 'image' not in request.files:
        flash('Нет файла!', 'danger')
        return redirect(url_for('admin_dashboard'))
    
    file = request.files['image']
    if file.filename == '':
        flash('Нет выбранного файла!', 'danger')
        return redirect(url_for('admin_dashboard'))
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        import time
        name, ext = os.path.splitext(filename)
        filename = f"{int(time.time())}_{name}{ext}"
        
        # Убедимся, что папка существует
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        
        order = GalleryImage.query.count()
        image = GalleryImage(filename=filename, original_name=file.filename, order=order)
        db.session.add(image)
        db.session.commit()
        flash('Фото загружено!', 'success')
    else:
        flash('Неподдерживаемый формат!', 'danger')
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/image/delete/<int:id>')
@admin_required
def delete_image(id):
    image = GalleryImage.query.get_or_404(id)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], image.filename)
    if os.path.exists(filepath):
        os.remove(filepath)
    db.session.delete(image)
    db.session.commit()
    flash('Фото удалено!', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/settings', methods=['POST'])
@admin_required
def update_settings():
    site_title = SiteSetting.query.filter_by(key='site_title').first()
    site_title.value = request.form.get('site_title')
    
    site_subtitle = SiteSetting.query.filter_by(key='site_subtitle').first()
    site_subtitle.value = request.form.get('site_subtitle')
    
    new_password = request.form.get('new_password')
    if new_password and len(new_password) >= 4:
        admin_pass = SiteSetting.query.filter_by(key='admin_password').first()
        admin_pass.value = new_password
        flash('Настройки обновлены! Пароль изменён.', 'success')
    else:
        flash('Настройки обновлены!', 'success')
    
    db.session.commit()
    return redirect(url_for('admin_dashboard'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000, debug=True)
