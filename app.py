from flask import Flask, render_template, redirect, url_for, request, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, UserMixin, current_user
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io
import base64
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///budget.db'
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    budget = db.Column(db.Float, default=0.0)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    description = db.Column(db.String(200))
    amount = db.Column(db.Float)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    type = db.Column(db.String(10))  # income or expense

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if User.query.filter_by(username=username).first():
            flash('Username already exists')
            return redirect(url_for('register'))
        user = User(username=username, password=password)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please log in.')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username, password=password).first()
        if user:
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/dashboard', methods=['GET', 'POST'])
@login_required
def dashboard():
    if request.method == 'POST':
        # Set monthly budget
        budget = float(request.form['budget'])
        current_user.budget = budget
        db.session.commit()
        flash('Budget updated!')
    # Budget progress
    expenses = db.session.query(db.func.sum(Transaction.amount)).filter_by(user_id=current_user.id, type='expense').scalar() or 0
    progress = (expenses / current_user.budget * 100) if current_user.budget else 0
    return render_template('dashboard.html', budget=current_user.budget, expenses=expenses, progress=progress)

@app.route('/transactions', methods=['GET', 'POST'])
@login_required
def transactions():
    if request.method == 'POST':
        description = request.form['description']
        amount = float(request.form['amount'])
        type_ = request.form['type']
        if type_ == 'expense':
            amount = -abs(amount)
        else:
            amount = abs(amount)
        t = Transaction(user_id=current_user.id, description=description, amount=amount, type=type_)
        db.session.add(t)
        db.session.commit()
        flash('Transaction added!')
    user_transactions = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.date.desc()).all()
    return render_template('transactions.html', transactions=user_transactions)

@app.route('/edit_transaction/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_transaction(id):
    t = Transaction.query.get_or_404(id)
    if request.method == 'POST':
        t.description = request.form['description']
        t.amount = float(request.form['amount'])
        t.type = request.form['type']
        db.session.commit()
        flash('Transaction updated!')
        return redirect(url_for('transactions'))
    return render_template('edit_transaction.html', transaction=t)

@app.route('/visualization')
@login_required
def visualization():
    transactions = Transaction.query.filter_by(user_id=current_user.id).all()
    expenses = [abs(t.amount) for t in transactions if t.type == 'expense']
    incomes = [t.amount for t in transactions if t.type == 'income']
    labels = ['Expenses', 'Incomes']
    values = [sum(expenses), sum(incomes)]
    plt.figure(figsize=(4,4))
    plt.pie(values, labels=labels, autopct='%1.1f%%', colors=['#e57373', '#81c784'])
    plt.title('Expense vs Income')
    img = io.BytesIO()
    plt.savefig(img, format='png')
    img.seek(0)
    plot_url = base64.b64encode(img.getvalue()).decode()
    plt.close()
    return render_template('visualization.html', plot_url=plot_url)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)