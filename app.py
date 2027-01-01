
import json
import sqlite3
import hashlib
import secrets
import base64
import mimetypes
from pathlib import Path

import numpy as np
import streamlit as st
import tensorflow as tf
from PIL import Image, ImageOps
from recycle_info import get_info


# =====================================================
# PROJECT PATHS AND PAGE SETTINGS
# =====================================================

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
DATABASE = BASE_DIR / "users.db"

st.set_page_config(
    page_title="Smart E-Waste Assistant",
    page_icon="♻️",
    layout="wide"
)


# =====================================================
# DATABASE AND USER AUTHENTICATION
# =====================================================

def create_database():
    connection = sqlite3.connect(DATABASE)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL COLLATE NOCASE UNIQUE,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL
        )
    """)

    connection.commit()
    connection.close()


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        310000
    ).hex()


def register_user(username, password):
    username = username.strip()

    if len(username) < 3:
        return False, "Username must contain at least 3 characters."

    if not username.replace("_", "").isalnum():
        return False, "Use only letters, numbers and underscores in username."

    if len(password) < 8:
        return False, "Password must contain at least 8 characters."

    salt = secrets.token_hex(16)
    password_hash = hash_password(password, salt)

    try:
        connection = sqlite3.connect(DATABASE)

        connection.execute(
            "INSERT INTO users (username, password_hash, salt) VALUES (?, ?, ?)",
            (username, password_hash, salt)
        )

        connection.commit()
        connection.close()

        return True, "Account created successfully. You can now log in."

    except sqlite3.IntegrityError:
        return False, "This username already exists. Please choose another."


def verify_user(username, password):
    connection = sqlite3.connect(DATABASE)

    result = connection.execute(
        "SELECT password_hash, salt FROM users WHERE username = ?",
        (username.strip(),)
    ).fetchone()

    connection.close()

    if result is None:
        return False

    stored_hash, salt = result
    entered_hash = hash_password(password, salt)

    return secrets.compare_digest(stored_hash, entered_hash)


create_database()


# =====================================================
# IMAGE BACKGROUND FUNCTION
# =====================================================

def set_background(image_name):
    image_path = ASSETS_DIR / image_name

    if not image_path.exists():
        st.warning(f"Background image not found: {image_name}")
        return

    mime_type = mimetypes.guess_type(image_path.name)[0]

    if not mime_type:
        mime_type = "image/png"

    with open(image_path, "rb") as image_file:
        encoded_image = base64.b64encode(
            image_file.read()
        ).decode()

    background_css = f"""
    <style>

    .stApp {{
        background-image:
            linear-gradient(
                rgba(241, 250, 245, 0.91),
                rgba(237, 249, 245, 0.91)
            ),
            url("data:{mime_type};base64,{encoded_image}");

        background-size: cover;
        background-position: center;
        background-attachment: fixed;
        background-repeat: no-repeat;
    }}

    </style>
    """

    st.markdown(background_css, unsafe_allow_html=True)


# =====================================================
# GENERAL APPLICATION DESIGN
# =====================================================

st.markdown("""
<style>

[data-testid="stSidebar"] {
    background-color: #e1f2e9;
}

.main-title {
    color: #08745a;
    font-size: 34px;
    font-weight: 800;
}

.hero {
    padding: 26px;
    border-radius: 18px;
    background: linear-gradient(115deg, #075b48, #159b78);
    color: white;
    margin-bottom: 22px;
}

.hero h1 {
    color: white;
    margin-bottom: 8px;
}

.hero p {
    color: #e5fff4;
    font-size: 17px;
}

.card {
    background: rgba(255, 255, 255, 0.91);
    border: 1px solid #d7eadf;
    border-radius: 15px;
    padding: 22px;
    min-height: 150px;
    margin-bottom: 14px;
}

.card h3 {
    color: #08745a;
}

.result {
    background: rgba(225, 246, 233, 0.95);
    border: 1px solid #bce6cc;
    border-left: 6px solid #159b63;
    border-radius: 14px;
    padding: 20px;
    margin: 14px 0;
}

.heading {
    color: #09664f;
    font-size: 25px;
    font-weight: 750;
    margin: 18px 0 12px;
}

div.stButton > button,
div.stFormSubmitButton > button {
    background: #087b5c;
    color: white;
    border: none;
    border-radius: 10px;
    font-weight: 650;
    min-height: 42px;
}

div.stButton > button:hover,
div.stFormSubmitButton > button:hover {
    background: #056448;
    color: white;
}

</style>
""", unsafe_allow_html=True)


# =====================================================
# LOAD AI MODEL
# =====================================================

@st.cache_resource
def load_model():

    model = tf.keras.models.load_model(
        BASE_DIR / "ewaste_model.keras"
    )

    labels = json.loads(
        (BASE_DIR / "labels.json").read_text(
            encoding="utf-8"
        )
    )

    return model, labels


if not (BASE_DIR / "ewaste_model.keras").exists():
    st.error("AI model not found. Check ewaste_model.keras.")
    st.stop()

if not (BASE_DIR / "labels.json").exists():
    st.error("labels.json file not found.")
    st.stop()

try:
    model, labels = load_model()

except Exception as error:
    st.error("Unable to load the AI model.")
    st.exception(error)
    st.stop()


# =====================================================
# IMAGE PREDICTION
# =====================================================

def predict_image(image):

    image = ImageOps.exif_transpose(image).convert("RGB")

    image = image.resize(
        (224, 224),
        Image.Resampling.BILINEAR
    )

    image_array = np.asarray(
        image,
        dtype="float32"
    )

    image_array = np.expand_dims(
        image_array,
        axis=0
    )

    predictions = model(
        image_array,
        training=False
    ).numpy()[0]

    best_index = int(np.argmax(predictions))

    predicted_label = labels[best_index]

    confidence = float(predictions[best_index])

    return predicted_label, confidence


# =====================================================
# DISPLAY IDENTIFICATION RESULT
# =====================================================

def show_result(image):

    prediction, confidence = predict_image(image)

    st.markdown(
        '<div class="heading">AI Identification Result</div>',
        unsafe_allow_html=True
    )

    if prediction.lower() == "non_e_waste":

        st.warning(
            f"This image appears to be outside the supported "
            f"e-waste categories. Confidence: {confidence:.2%}."
        )

        return

    if confidence < 0.60:

        st.warning(
            f"The model is uncertain ({confidence:.2%}). "
            "Try a clearer image showing one electronic item."
        )

        return

    st.markdown(
        f"""
        <div class="result">
            <h2 style="color:#075b48">♻️ {prediction}</h2>
            <h3 style="color:#087b5c">
                Confidence: {confidence:.2%}
            </h3>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.progress(
        confidence,
        text="Model confidence"
    )

    category, materials, advice = get_info(prediction)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### 📦 Waste category")
        st.write(category)

    with col2:
        st.markdown("#### 🧪 Materials")
        st.write(materials)

    st.markdown("#### ♻️ Disposal instructions")
    st.success(advice)

    st.markdown("#### ⚠️ Safety recommendations")

    if "battery" in prediction.lower():

        st.warning(
            "Do not open, puncture, crush or burn batteries. "
            "Use an authorised battery collection facility."
        )

    elif "pcb" in prediction.lower():

        st.warning(
            "Do not heat circuit boards or use chemicals "
            "to extract metals at home. Use an authorised recycler."
        )

    else:

        st.warning(
            "Avoid unsafe dismantling. Use authorised "
            "e-waste collection and recycling facilities."
        )

    st.caption(
        "AI results are predictions. Verify the item before "
        "making disposal decisions."
    )


# =====================================================
# SESSION STATE
# =====================================================

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "username" not in st.session_state:
    st.session_state.username = ""


# =====================================================

# LOGIN AND REGISTRATION PAGE
# =====================================================

if not st.session_state.logged_in:

    set_background("banner.png")

    st.title("♻️ Smart E-Waste Assistant")

    st.write(
        "Identify electronic waste and discover "
        "responsible recycling solutions."
    )

    st.divider()

    _, middle, _ = st.columns([1, 1.5, 1])

    with middle:

        login_tab, register_tab = st.tabs(
            ["🔐 Login", "📝 Create Account"]
        )

        # ---------------- LOGIN ----------------

        with login_tab:

            st.subheader("Welcome Back")

            st.write("Login to access your E-Waste Assistant dashboard.")

            with st.form("login_form"):

                login_username = st.text_input(
                    "Username",
                    placeholder="Enter your username"
                )

                login_password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password"
                )

                login_button = st.form_submit_button(
                    "Login",
                    use_container_width=True
                )

            if login_button:

                if not login_username.strip() or not login_password:

                    st.warning(
                        "Please enter both username and password."
                    )

                elif verify_user(login_username, login_password):

                    st.session_state.logged_in = True
                    st.session_state.username = login_username.strip()

                    st.success("Login successful!")

                    st.rerun()

                else:

                    st.error("Incorrect username or password.")

        # ---------------- REGISTRATION ----------------

        with register_tab:

            st.subheader("Create Your Account")

            st.write(
                "Register with a username and password "
                "to start using the application."
            )

            with st.form("register_form"):

                new_username = st.text_input(
                    "Create Username",
                    placeholder="Choose a username"
                )

                new_password = st.text_input(
                    "Create Password",
                    type="password",
                    placeholder="Minimum 8 characters"
                )

                confirm_password = st.text_input(
                    "Confirm Password",
                    type="password",
                    placeholder="Enter password again"
                )

                register_button = st.form_submit_button(
                    "Create Account",
                    use_container_width=True
                )

            if register_button:

                if new_password != confirm_password:

                    st.error("Passwords do not match.")

                else:

                    success, message = register_user(
                        new_username,
                        new_password
                    )

                    if success:
                        st.success(message)

                    else:
                        st.error(message)

    st.stop()



# =====================================================
# SIDEBAR NAVIGATION
# =====================================================

pages = [
    "Home",
    "Identify E-Waste",
    "Categories",
    "About Project"
]

with st.sidebar:

    st.markdown("## ♻️ E-Waste Assistant")

    st.caption(
        f"Welcome, {st.session_state.username}"
    )

    st.markdown("---")

    page = st.radio(
        "Navigation",
        pages
    )

    st.markdown("---")

    st.markdown("### Supported Categories")

    for item in labels:

        st.write(
            "• " + item.replace("_", " ")
        )

    st.markdown("---")

    if st.button(
        "Log out",
        use_container_width=True
    ):

        st.session_state.logged_in = False
        st.session_state.username = ""

        st.rerun()


# =====================================================
# HOME PAGE
# =====================================================


if page == "Home":

    set_background("banner.png")

    st.title("♻️ Smart E-Waste Management")

    st.write(
        "Identify electronic waste and discover "
        "responsible recycling solutions."
    )

    st.divider()

    st.header("Welcome to Your E-Waste Dashboard")

    st.write(
        "Electronic waste can contain valuable recoverable "
        "materials and substances that need careful handling. "
        "This application uses an image classification model "
        "to recognise supported categories and provide recycling guidance."
    )

    st.subheader("Explore Our Features")

    col1, col2 = st.columns(2)

    with col1:
        st.image("assets/identification.jpg", use_container_width=True)
        st.subheader("📷 AI Identification")
        st.write(
            "Upload or capture an image and let the trained "
            "AI model predict its category."
        )

    with col2:
        st.image("assets/categories.png", use_container_width=True)
        st.subheader("♻️ E-Waste Categories")
        st.write(
            "Explore different electronic waste categories "
            "supported by our application."
        )

    st.divider()

    col3, col4 = st.columns(2)

    with col3:
        st.image("assets/about.png", use_container_width=True)
        st.subheader("🌱 Environmental Awareness")
        st.write(
            "Understand the importance of reuse, recycling "
            "and responsible electronic waste management."
        )

    with col4:
        st.image("assets/banner.png", use_container_width=True)
        st.subheader("🔍 Smart Waste Management")
        st.write(
            "Use AI-powered image classification to learn "
            "about electronic waste."
        )

    st.divider()

    st.header("Get Started")

    st.info(
        "Select Identify E-Waste from the sidebar "
        "to analyse an electronic item."
    )

    st.subheader("Supported Categories")

    st.write(
        ", ".join(item.replace("_", " ") for item in labels)
    )



# =====================================================
# IDENTIFY E-WASTE PAGE
# =====================================================


elif page == "Identify E-Waste":

    set_background("identification.jpg")

    st.title("🔎 E-Waste Identification")

    st.write(
        "Upload an image or use your camera "
        "to analyse one electronic item."
    )

    st.divider()

    method = st.radio(
        "Choose image source",
        ["Upload Image", "Camera Capture"],
        horizontal=True
    )

    if method == "Upload Image":

        file = st.file_uploader(
            "Choose an image",
            type=["jpg", "jpeg", "png"]
        )

    else:

        file = st.camera_input(
            "Take a picture of the electronic item"
        )

    if file is not None:

        try:

            image = ImageOps.exif_transpose(
                Image.open(file)
            ).convert("RGB")

            left, right = st.columns([1, 1.1])

            with left:

                st.image(
                    image,
                    caption="Selected image",
                    use_container_width=True
                )

            with right:

                st.subheader("Ready to Identify?")

                st.write(
                    "Keep one item in focus and avoid "
                    "a cluttered background."
                )

                if st.button(
                    "🔍 Identify E-Waste",
                    use_container_width=True
                ):

                    with st.spinner(
                        "AI is analysing your image..."
                    ):

                        show_result(image)

        except Exception as error:

            st.error("Unable to process this image.")
            st.exception(error)



# =====================================================
# CATEGORIES PAGE
# =====================================================


elif page == "Categories":

    set_background("categories.png")

    st.title("📚 E-Waste Categories")

    st.write(
        "Explore the different categories supported "
        "by our trained AI model."
    )

    st.divider()

    icons = {
        "battery": "🔋",
        "cable": "🔌",
        "keyboard": "⌨️",
        "laptop": "💻",
        "mobile": "📱",
        "mouse": "🖱️",
        "pcb": "🧩",
        "non_e_waste": "🚫"
    }

    descriptions = {
        "battery": "Electronic batteries requiring careful handling.",
        "cable": "Electrical and electronic connecting cables.",
        "keyboard": "Computer keyboards and their components.",
        "laptop": "Portable computers and their components.",
        "mobile": "Mobile phones and their electronic components.",
        "mouse": "Computer input devices.",
        "pcb": "Printed circuit boards and electronic components.",
        "non_e_waste": "Images outside the supported e-waste categories."
    }

    columns = st.columns(2)

    for i, label in enumerate(labels):

        name = label.replace("_", " ")
        key = label.lower()

        with columns[i % 2]:

            st.image(
                "assets/categories.png",
                use_container_width=True
            )

            st.subheader(
                f"{icons.get(key, '♻️')} {name}"
            )

            st.write(
                descriptions.get(
                    key,
                    "Supported image classification category."
                )
            )

            st.divider()

    st.caption(
        "Prediction quality depends on image clarity "
        "and how closely the image matches the training data."
    )



# =====================================================
# ABOUT PROJECT PAGE
# =====================================================


elif page == "About Project":

    set_background("about.png")

    st.title("ℹ️ About the Project")

    st.write(
        "Artificial intelligence for awareness "
        "and responsible e-waste management."
    )

    st.divider()

    st.image(
        "assets/about.png",
        use_container_width=True
    )

    st.header("Project Title")

    st.write(
        "AI-Based Smart E-Waste Identification "
        "and Recycling Assistant"
    )

    st.divider()

    st.header("Project Objective")

    st.write(
        "To develop an AI-based application that identifies "
        "electronic waste from images and provides information "
        "about recyclable materials, potential reuse and "
        "safer disposal practices."
    )

    st.divider()

    st.header("Technologies Used")

    technologies = {
        "Python": "Main programming language",
        "TensorFlow": "Deep learning framework",
        "MobileNetV2": "Pretrained image classification architecture",
        "Streamlit": "Web application interface",
        "NumPy": "Numerical operations",
        "Pillow": "Image processing",
        "SQLite": "User account storage"
    }

    for technology, purpose in technologies.items():

        st.subheader(technology)
        st.write(purpose)

    st.divider()

    st.header("How It Works")

    st.write("""
    1. The user uploads an image or captures one using the camera.

    2. The image is resized and prepared for the trained model.

    3. The model predicts the most likely supported category.

    4. The application displays the prediction, confidence
       and recycling information.
    """)

    st.divider()

    st.header("Environmental Benefits")

    st.write("""
    - Encourages awareness of electronic waste categories.
    - Promotes reuse and responsible recycling.
    - Explains that some electronic components require careful handling.
    - Supports awareness of material recovery and safe disposal.
    """)

    st.divider()

    st.header("Future Enhancements")

    st.write("""
    - Add more categories and diverse training images.
    - Improve recognition of unsupported objects.
    - Add verified recycling-centre information.
    - Maintain prediction history.
    - Develop a mobile application.
    """)



# =====================================================
# FOOTER
# =====================================================

st.markdown("---")

st.write(
    "♻️ AI-Based Smart E-Waste Identification "
    "and Recycling Assistant"
)

st.caption(
    "Mini Project | Promoting Responsible E-Waste Management"
)
