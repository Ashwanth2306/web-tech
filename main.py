from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy.exc import IntegrityError
from functools import wraps
from . import db
from .models import User, Doctor, PharmaStock
from .forms import LoginForm, SignupForm, DoctorForm, DrugForm

# --- Blueprints ---
main = Blueprint("main", __name__)
auth = Blueprint("auth", __name__)
admin = Blueprint("admin", __name__)

# --- Custom Decorators ---
def admin_required(func):
    from functools import wraps
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.is_admin:
            flash("Admin privileges required.", "danger")
            return redirect(url_for("main.index"))
        return func(*args, **kwargs)
    return wrapper

# --- Main Routes ---
@main.route("/")
def index():
    return render_template("index.html")

@main.route("/pharma")
def pharma():
    drugs = PharmaStock.query.order_by(PharmaStock.drug_name.asc()).all()
    return render_template("pharma.html", drugs=drugs)

@main.route("/hospital")
def hospital():
    doctors = Doctor.query.order_by(Doctor.name.asc()).all()
    return render_template("hospital.html", doctors=doctors)

# --- Auth Routes ---
@auth.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data.strip()).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            flash("Signed in successfully.", "success")
            next_url = request.args.get("next") or url_for("main.index")
            return redirect(next_url)
        flash("Invalid username or password", "danger")
    return render_template("login.html", form=form)

@auth.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    
    form = SignupForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        # Logic: if code is 9090, make them an admin
        is_admin = form.verification_code.data.strip() == "9090" if form.verification_code.data else False
        
        new_user = User(username=username, is_admin=is_admin)
        new_user.set_password(form.password.data)
        
        try:
            db.session.add(new_user)
            db.session.commit()
            flash("Account created. Please log in.", "success")
            return redirect(url_for("auth.login"))
        except IntegrityError:
            db.session.rollback()
            flash("Username already exists.", "warning")
        except Exception as exc:
            db.session.rollback()
            flash(f"Error creating account: {exc}", "danger")
            
    return render_template("signup.html", form=form)

@auth.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("main.index"))

# --- Admin Routes ---
@admin.route("/admin", methods=["GET", "POST"])
@login_required
@admin_required
def admin_dashboard():
    doctor_form = DoctorForm()
    drug_form = DrugForm()
    
    # Handle Doctor Addition
    if doctor_form.validate_on_submit() and request.form.get("form_name") == "doctor":
        try:
            doctor = Doctor(
                name=doctor_form.name.data.strip(),
                specialization=doctor_form.specialization.data.strip(),
            )
            db.session.add(doctor)
            db.session.commit()
            flash("Doctor added.", "success")
            return redirect(url_for("admin.admin_dashboard"))
        except Exception as exc:
            db.session.rollback()
            flash(f"Error adding doctor: {exc}", "danger")
            
    # Handle Drug Addition (Upsert logic)
    if drug_form.validate_on_submit() and request.form.get("form_name") == "drug":
        try:
            existing = PharmaStock.query.filter_by(
                drug_name=drug_form.drug_name.data.strip()
            ).first()
            
            if existing:
                existing.quantity = drug_form.quantity.data
                existing.expiry_days = drug_form.expiry_days.data
            else:
                new_drug = PharmaStock(
                    drug_name=drug_form.drug_name.data.strip(),
                    quantity=drug_form.quantity.data,
                    expiry_days=drug_form.expiry_days.data
                )
                db.session.add(new_drug)
            
            db.session.commit()
            flash("Drug saved.", "success")
            return redirect(url_for("admin.admin_dashboard"))
        except Exception as exc:
            db.session.rollback()
            flash(f"Error saving drug: {exc}", "danger")

    # Dashboard Data
    doctors = Doctor.query.order_by(Doctor.name.asc()).all()
    drugs = PharmaStock.query.order_by(PharmaStock.drug_name.asc()).all()
    users = User.query.order_by(User.created_at.desc()).all()
    
    return render_template(
        "admin.html",
        doctor_form=doctor_form,
        drug_form=drug_form,
        doctors=doctors,
        drugs=drugs,
        users=users,
    )

@admin.route("/admin/doctor/<int:doctor_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_doctor(doctor_id: int):
    doc = Doctor.query.get_or_404(doctor_id)
    try:
        db.session.delete(doc)
        db.session.commit()
        flash("Doctor removed.", "info")
    except Exception as exc:
        db.session.rollback()
        flash(f"Error removing doctor: {exc}", "danger")
    return redirect(url_for("admin.admin_dashboard"))

@admin.route("/admin/drug/<int:drug_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_drug(drug_id: int):
    drug = PharmaStock.query.get_or_404(drug_id)
    try:
        db.session.delete(drug)
        db.session.commit()
        flash("Drug deleted.", "info")
    except Exception as exc:
        db.session.rollback()
        flash(f"Error deleting drug: {exc}", "danger")
    return redirect(url_for("admin.admin_dashboard"))

# --- Blueprint Registration Function ---
def register_blueprints(app):
    app.register_blueprint(main)
    app.register_blueprint(auth, url_prefix="/")
    app.register_blueprint(admin)
