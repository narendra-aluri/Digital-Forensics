import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'forensics-dev-secret-key-2024')
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    DATABASE_DIR = os.path.join(BASE_DIR, 'database')
    os.makedirs(DATABASE_DIR, exist_ok=True)
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(DATABASE_DIR, 'forensics.db')}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    PROCESSED_FOLDER = os.path.join(BASE_DIR, 'processed')
    RECOVERED_FOLDER = os.path.join(BASE_DIR, 'recovered')
    MODELS_FOLDER = os.path.join(BASE_DIR, 'models')
    MAX_CONTENT_LENGTH = 500 * 1024 * 1024
    ALLOWED_EXTENSIONS = {'zip', 'db', 'json', 'jpg', 'jpeg', 'png', 'pdf', 'docx', 'txt', 'raw', 'img', 'dd', 'sqlite', 'sqlite3'}
    CORS_ORIGINS = ['http://localhost:5173', 'http://localhost:3000']
    DEBUG = True
    LOG_LEVEL = 'INFO'

    @staticmethod
    def init_app(app):
        for folder in [Config.UPLOAD_FOLDER, Config.PROCESSED_FOLDER, Config.RECOVERED_FOLDER, Config.MODELS_FOLDER]:
            os.makedirs(folder, exist_ok=True)
