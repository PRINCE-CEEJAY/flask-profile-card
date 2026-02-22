from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from werkzeug.utils import secure_filename, send_from_directory
from sqlalchemy.exc import IntegrityError
import os
import uuid

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///profiles.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)


CORS(app, origins=["http://localhost:5173"])

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER



class Profile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    image = db.Column(db.String, nullable=False, unique=True)
    name = db.Column(db.String, nullable=False)
    description = db.Column(db.String, nullable=False)

    def to_dict(self):
        return {
            "image": f"https://localhost:5000/upload/{self.image}",
            "name": self.name,
            "description": self.description
        }

ALLOWED_EXTENSIONS = {"jpg", "png", "jpeg", "webp"}

# HELPERS
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def save_image(image_file):
    filename = secure_filename(image_file.filename)

    if not allowed_file(filename):
        return None
    
    unique_name = f"{uuid.uuid4()}_{filename}"
    file_path = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)

    image_file.save(file_path)

    return unique_name

def add_profile():
    data = request.form
    name = data.get("name")
    description = data.get("description")
    image_file = request.files.get("image")

    if not all([name, description, image_file]):
        return jsonify({"response": "all fields are required"}), 400
    
    unique_name = save_image(image_file)

    if not unique_name:
        return jsonify({"response": "invalid image type"}), 400
    
    new_profile = Profile(
        name = name,
        description = description,
        image = unique_name
    )

    try:
        db.session.add(new_profile)
        db.session.commit()
        return jsonify({"response": "profile created successfully", "data": new_profile.to_dict()}), 200    
    except IntegrityError:
        db.session.rollback()
        return jsonify({"response": "profile already exists"}), 400

def get_profiles():
    users = Profile.query.all()  
    profiles = [user.to_dict() for user in users]
    return jsonify({"data": profiles}), 200

def get_profile(id):
    user = db.session.get(Profile, id)
    if not user:
        return jsonify({"response": "no profile with the given ID in the database"}), 404
    return jsonify({"data": user.to_dict()}), 200

def delete_profile(id):
    user = db.session.get(Profile, id)
    if not user:
        return jsonify({"response": "no profile with the given ID in the database"}), 404
    
    # delete image from storage
    if os.path.exists(user.image):
        os.remove(user.image)
    
    db.session.delete(user)
    db.session.commit()

    return jsonify({"response": "profile deleted successfully"}), 200

def update_profile(id):
    user = db.session.get(Profile, id)

    if not user:
        return jsonify({"response": "no profile with the given ID in the database"}), 404

    data = request.form
    name = data.get("name", user.name)
    description = data.get("description", user.description)
    image_file = request.files.get("image")
    
    # handle image file
    if image_file:
        new_image = save_image(image_file)

        if not new_image:
            return jsonify({"response": "invalid image type"}), 400
     
        # delete old image       
        if os.path.exists(user.image):
            os.remove(user.image)
        
        user.image = new_image

        user.name = name
        user.description = description

        db.session.commit()

        return jsonify({"response": "profile updated succesfully", "data": user.to_dict()}), 200

@app.route("/upload/<filename>")
def serve_image(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

@app.route("/profile", defaults={"id": None}, methods=["POST", "GET"])
@app.route("/profile/<int:id>", methods=["GET", "PUT", "DELETE"])
def profile_route(id):

    if request.method == "POST":
        return add_profile()

    elif request.method == "GET":
        if id is None:
            return get_profiles()
        return get_profile(id)

    elif request.method == "PUT":
        return update_profile(id)

    elif request.method == "DELETE":
        return delete_profile(id)
    

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)

