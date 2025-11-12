import os
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from datetime import datetime
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from flask_migrate import Migrate


migrate = Migrate(app, db)
# Config
UPLOAD_FOLDER = 'uploads'  # local fallback folder
ALLOWED_EXT = {'png','jpg','jpeg','gif'}

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY','dev-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL','sqlite:///blog.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['S3_BUCKET'] = os.environ.get('S3_BUCKET')  # if set, app will try to upload to S3
app.config['S3_REGION'] = os.environ.get('S3_REGION','us-east-1')

db = SQLAlchemy(app)

# Flask-Login
login_manager = LoginManager()
login_manager.login_view = 'login'  # redirect to this view when login required
login_manager.init_app(app)

# Models
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    image_url = db.Column(db.String(512), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    author = db.relationship('User', backref=db.backref('posts', lazy=True))

    def __repr__(self):
        return f"<Post {self.id} {self.title}>"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Helpers
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXT

def upload_to_s3(file_obj, filename):
    """Uploads file-like object to S3 and returns public URL. Raises on failure."""
    session = boto3.session.Session()
    s3 = session.client('s3', region_name=app.config.get('S3_REGION'))
    bucket = app.config.get('S3_BUCKET')
    if not bucket:
        raise RuntimeError('S3_BUCKET not configured')
    try:
        s3.upload_fileobj(file_obj, bucket, filename, ExtraArgs={'ACL':'public-read', 'ContentType': file_obj.content_type})
        location = s3.get_bucket_location(Bucket=bucket).get('LocationConstraint')
        if location is None:
            url = f"https://{bucket}.s3.amazonaws.com/{filename}"
        else:
            url = f"https://{bucket}.s3.{location}.amazonaws.com/{filename}"
        return url
    except (BotoCoreError, ClientError) as e:
        raise

# Routes: posts
@app.route('/')
def index():
    posts = Post.query.order_by(Post.created_at.desc()).all()
    return render_template('index.html', posts=posts)

@app.route('/post/<int:post_id>')
def view_post(post_id):
    post = Post.query.get_or_404(post_id)
    return render_template('view_post.html', post=post)

# Protect create_post with login_required
@app.route('/create', methods=['GET','POST'])
@login_required
def create_post():
    if request.method == 'POST':
        title = request.form.get('title','').strip()
        body = request.form.get('body','').strip()
        file = request.files.get('image')
        image_url = None

        if not title or not body:
            flash('Title and body are required','warning')
            return redirect(url_for('create_post'))

        if file and file.filename != '':
            if not allowed_file(file.filename):
                flash('File type not allowed','danger')
                return redirect(url_for('create_post'))
            filename = secure_filename(file.filename)
            if app.config.get('S3_BUCKET'):
                try:
                    file.stream.seek(0)
                    image_url = upload_to_s3(file, f'blog_images/{datetime.utcnow().strftime("%Y%m%d%H%M%S")}_{filename}')
                except Exception as e:
                    flash('S3 upload failed, saving locally instead: ' + str(e),'warning')
                    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
                    local_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    file.save(local_path)
                    image_url = url_for('uploaded_file', filename=filename)
            else:
                os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
                local_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(local_path)
                image_url = url_for('uploaded_file', filename=filename)

        post = Post(title=title, body=body, image_url=image_url, author=current_user)
        db.session.add(post)
        db.session.commit()
        flash('Post created!','success')
        return redirect(url_for('index'))

    return render_template('create_post.html')

@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# ---- Authentication routes ----
@app.route('/register', methods=['GET','POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','').strip()
        if not username or not password:
            flash('Username and password required', 'warning')
            return redirect(url_for('register'))
        if User.query.filter_by(username=username).first():
            flash('Username already taken', 'danger')
            return redirect(url_for('register'))
        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('Registered! Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','').strip()
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            flash('Logged in successfully', 'success')
            next_page = request.args.get('next') or url_for('index')
            return redirect(next_page)
        flash('Invalid credentials','danger')
        return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out','success')
    return redirect(url_for('index'))

# Run
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 8000)), debug=os.environ.get('FLASK_DEBUG','1')=='1')
