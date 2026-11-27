"""
Artifact & Message Classifier Module
Provides ML-based classification of forensic artifacts and messaging communications:
1. File Artifact Classifier: RandomForest model for binary file-type categorization.
2. Forensic Message Classifier: TF-IDF + LogisticRegression model with exact
   linear feature attribution for corporate insider threat investigation.
"""
import os
import math
import json
import logging
from collections import Counter
from datetime import datetime
import numpy as np
import pandas as pd
import joblib

from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
from sklearn.model_selection import train_test_split

logger = logging.getLogger(__name__)

# File Artifact Categories (for disk evidence carving & classification)
CATEGORIES = [
    'Communication Records',
    'Documents',
    'Images',
    'Videos',
    'Audio',
    'Application Databases',
    'Cache Files',
    'Unknown'
]

# Message Categories for Corporate Insider Threat Investigation
MESSAGE_CATEGORIES = [
    'Normal / Benign communication',
    'Suspicious communication',
    'Potential data leakage indicators',
    'Policy violation indicators',
    'Unknown / Requires analyst review'
]

COMMON_EXTENSIONS = [
    '.db', '.sqlite', '.sqlite3', '.json', '.xml', '.txt', '.pdf', '.docx',
    '.xlsx', '.pptx', '.jpg', '.jpeg', '.png', '.gif', '.mp4', '.avi',
    '.mkv', '.mp3', '.wav', '.cache', '.log', '.dat', '.tmp', '.bin', '.unknown'
]

FEATURE_COLUMNS = [
    'ext_index',
    'file_size_kb',
    'has_text_content',
    'byte_entropy',
    'is_sqlite',
    'is_json',
    'has_media_signature',
    'word_count'
]

# Forensic text corpus for training the insider threat communication model
MESSAGE_TRAINING_CORPUS = [
    # Normal / Benign communication
    ("Please review the project document.", "Normal / Benign communication"),
    ("I will review it today.", "Normal / Benign communication"),
    ("The meeting is scheduled for tomorrow.", "Normal / Benign communication"),
    ("Received. Thank you.", "Normal / Benign communication"),
    ("Good morning everyone, let us begin the morning standup.", "Normal / Benign communication"),
    ("Can you please send the calendar invitation for our client review?", "Normal / Benign communication"),
    ("The presentation slides for the quarterly planning are ready.", "Normal / Benign communication"),
    ("Thanks for sharing the updated sprint roadmap.", "Normal / Benign communication"),
    ("I have submitted the pull request for the login fix on GitHub.", "Normal / Benign communication"),
    ("Please find the architecture meeting notes attached.", "Normal / Benign communication"),
    ("Approved the budget request for team software licenses.", "Normal / Benign communication"),
    ("Let us schedule our quarterly one-on-one discussion next Tuesday.", "Normal / Benign communication"),
    ("Happy to help, let me know if you need any additional clarifications.", "Normal / Benign communication"),
    ("The release integration testing completed smoothly on the test server.", "Normal / Benign communication"),
    ("Let us grab lunch in the cafeteria at 12:30.", "Normal / Benign communication"),
    ("Please coordinate with the HR department for onboarding.", "Normal / Benign communication"),
    ("Submitted the travel expense report for approval.", "Normal / Benign communication"),
    ("Working remotely today, available on Slack and email.", "Normal / Benign communication"),
    ("Customer support ticket resolved and closed.", "Normal / Benign communication"),
    ("Drafting the release notes for version 2.4.", "Normal / Benign communication"),

    # Suspicious communication
    ("Please delete our chat history once you've reviewed the secret statements.", "Suspicious communication"),
    ("Meeting with the external contact at 16:00 UTC tomorrow offsite.", "Suspicious communication"),
    ("Keep this strictly confidential and off company communication channels.", "Suspicious communication"),
    ("Switch to Signal or Telegram right now so this message thread is not logged.", "Suspicious communication"),
    ("Do not mention our agreement to compliance officers or executive management.", "Suspicious communication"),
    ("Make sure no restricted records or disclosures can be traced back to us.", "Suspicious communication"),
    ("We should meet offline in private without company laptops or phones.", "Suspicious communication"),
    ("Are you completely certain this encrypted channel is untraceable by IT?", "Suspicious communication"),
    ("Clear your browser cache, temporary files, and messaging history immediately.", "Suspicious communication"),
    ("Use a secondary burner phone for all further confidential communications.", "Suspicious communication"),
    ("Delete all records of this conversation after reading it.", "Suspicious communication"),
    ("Do not save this file on the corporate workstation network.", "Suspicious communication"),
    ("We must conceal this transaction from internal auditing personnel.", "Suspicious communication"),
    ("Wipe the event logs on the server to prevent forensic detection.", "Suspicious communication"),
    ("Contact me on my personal unmonitored email address tonight.", "Suspicious communication"),

    # Potential data leakage indicators
    ("Transferring the internal audit figures to the secure private drive now.", "Potential data leakage indicators"),
    ("Yes, just finalized Q4_Financial_Report.pdf. Keep this strictly confidential.", "Potential data leakage indicators"),
    ("Sending the proprietary customer database and contact lists to my personal email.", "Potential data leakage indicators"),
    ("Exported client financial statements and account records to an external USB flash drive.", "Potential data leakage indicators"),
    ("I copied the unreleased trade secret source code and patent designs to cloud storage.", "Potential data leakage indicators"),
    ("Exfiltrating confidential revenue forecasts and sales data before the earnings release.", "Potential data leakage indicators"),
    ("Forwarding internal merger valuation documents to the external competitor contact.", "Potential data leakage indicators"),
    ("Uploading proprietary algorithms and research models to external personal account.", "Potential data leakage indicators"),
    ("Attached is the raw customer credit card and personally identifiable PII database dump.", "Potential data leakage indicators"),
    ("Transferring backup copies of restricted corporate disclosures to an offline USB disk.", "Potential data leakage indicators"),
    ("Leaking the confidential Q4 financial overview and quarterly performance reports.", "Potential data leakage indicators"),
    ("Extracted sensitive employee payroll data and banking records.", "Potential data leakage indicators"),
    ("Archived corporate IP and intellectual property files to external drive.", "Potential data leakage indicators"),
    ("Sending proprietary client pricing matrices to outside personal address.", "Potential data leakage indicators"),

    # Policy violation indicators
    ("The passcode for the encrypted archive is AlphaSecure99.", "Policy violation indicators"),
    ("Use my administrator root credentials to bypass the access control system.", "Policy violation indicators"),
    ("How do I disable the endpoint security DLP agent on my corporate laptop?", "Policy violation indicators"),
    ("Sharing the master database private SSH keys and production server credentials.", "Policy violation indicators"),
    ("I bypassed the corporate firewall and proxy restrictions to download hacking tools.", "Policy violation indicators"),
    ("Shared my employee password and authentication token with the temporary contractor.", "Policy violation indicators"),
    ("Installed unauthorized third-party remote desktop software on the production server.", "Policy violation indicators"),
    ("Disabled the security logging and audit daemon to run test scripts without alerts.", "Policy violation indicators"),
    ("Rotating the master administrator password off the record without opening a change ticket.", "Policy violation indicators"),
    ("Overriding security policies to grant unauthorized permissions to the external user.", "Policy violation indicators"),
    ("Sharing confidential VPN access tokens with unauthorized individuals.", "Policy violation indicators"),
    ("Circumventing endpoint restrictions by booting into an unapproved Linux live USB.", "Policy violation indicators")
]


def calculate_entropy(data: bytes) -> float:
    """Calculate Shannon entropy of byte data (0.0 to 8.0)."""
    if not data:
        return 0.0
    entropy = 0.0
    total = len(data)
    counts = Counter(data)
    for count in counts.values():
        p = count / total
        entropy -= p * math.log2(p)
    return round(entropy, 4)


class ArtifactClassifier:
    """
    Forensic Artifact & Message Classifier providing:
    - File artifact type prediction via RandomForest
    - Text message category prediction via TF-IDF + Logistic Regression
    - Transparent Explainable AI (XAI) feature attribution
    """

    def __init__(self, models_dir: str = None):
        if models_dir is None:
            from config import Config
            self.models_dir = Config.MODELS_FOLDER
        else:
            self.models_dir = models_dir
        os.makedirs(self.models_dir, exist_ok=True)

        # File classification paths
        self.rf_model_path = os.path.join(self.models_dir, 'rf_model.pkl')
        self.tfidf_path = os.path.join(self.models_dir, 'tfidf_vectorizer.pkl')
        self.lr_model_path = os.path.join(self.models_dir, 'lr_model.pkl')

        # Text / message classification paths
        self.msg_tfidf_path = os.path.join(self.models_dir, 'msg_tfidf_vectorizer.pkl')
        self.msg_lr_path = os.path.join(self.models_dir, 'msg_lr_model.pkl')

        self.rf_model = None
        self.tfidf_vectorizer = None
        self.lr_model = None

        self.msg_tfidf = None
        self.msg_lr = None

        self.categories = CATEGORIES
        self.message_categories = MESSAGE_CATEGORIES
        self.feature_columns = FEATURE_COLUMNS

    def generate_synthetic_dataset(self, n_samples: int = 500) -> pd.DataFrame:
        """Generates labeled training data for file-level forensic artifact classification."""
        np.random.seed(42)
        records = []

        per_cat = n_samples // len(CATEGORIES)
        remainder = n_samples % len(CATEGORIES)

        for i, category in enumerate(CATEGORIES):
            cat_samples = per_cat + (1 if i < remainder else 0)
            for _ in range(cat_samples):
                if category == 'Communication Records':
                    ext = np.random.choice(['.json', '.txt', '.db', '.sqlite'])
                    size_kb = float(np.random.uniform(5, 5000))
                    has_text = 1
                    entropy = float(np.random.uniform(3.5, 5.5))
                    is_sqlite = 1 if ext in ['.db', '.sqlite'] else 0
                    is_json = 1 if ext == '.json' else 0
                    has_media = 0
                    word_count = int(np.random.uniform(100, 10000))
                elif category == 'Documents':
                    ext = np.random.choice(['.pdf', '.docx', '.xlsx', '.txt'])
                    size_kb = float(np.random.uniform(50, 25000))
                    has_text = 1
                    entropy = float(np.random.uniform(6.5, 7.9))
                    is_sqlite = 0
                    is_json = 0
                    has_media = 0
                    word_count = int(np.random.uniform(500, 50000))
                elif category == 'Images':
                    ext = np.random.choice(['.jpg', '.jpeg', '.png', '.gif'])
                    size_kb = float(np.random.uniform(100, 15000))
                    has_text = 0
                    entropy = float(np.random.uniform(7.2, 7.99))
                    is_sqlite = 0
                    is_json = 0
                    has_media = 1
                    word_count = 0
                elif category == 'Videos':
                    ext = np.random.choice(['.mp4', '.avi', '.mkv'])
                    size_kb = float(np.random.uniform(5000, 500000))
                    has_text = 0
                    entropy = float(np.random.uniform(7.5, 8.0))
                    is_sqlite = 0
                    is_json = 0
                    has_media = 1
                    word_count = 0
                elif category == 'Audio':
                    ext = np.random.choice(['.mp3', '.wav'])
                    size_kb = float(np.random.uniform(1000, 50000))
                    has_text = 0
                    entropy = float(np.random.uniform(6.8, 7.95))
                    is_sqlite = 0
                    is_json = 0
                    has_media = 1
                    word_count = 0
                elif category == 'Application Databases':
                    ext = np.random.choice(['.db', '.sqlite', '.sqlite3'])
                    size_kb = float(np.random.uniform(20, 100000))
                    has_text = int(np.random.choice([0, 1]))
                    entropy = float(np.random.uniform(4.5, 6.8))
                    is_sqlite = 1
                    is_json = 0
                    has_media = 0
                    word_count = int(np.random.uniform(10, 5000))
                elif category == 'Cache Files':
                    ext = np.random.choice(['.cache', '.dat', '.tmp', '.log'])
                    size_kb = float(np.random.uniform(1, 2000))
                    has_text = int(np.random.choice([0, 1]))
                    entropy = float(np.random.uniform(2.0, 6.0))
                    is_sqlite = 0
                    is_json = 0
                    has_media = 0
                    word_count = int(np.random.uniform(0, 500))
                else:  # Unknown
                    ext = np.random.choice(['.bin', '.unknown', '.dat'])
                    size_kb = float(np.random.uniform(1, 10000))
                    has_text = int(np.random.choice([0, 1]))
                    entropy = float(np.random.uniform(1.0, 8.0))
                    is_sqlite = 0
                    is_json = 0
                    has_media = 0
                    word_count = int(np.random.uniform(0, 1000))

                ext_idx = COMMON_EXTENSIONS.index(ext) if ext in COMMON_EXTENSIONS else len(COMMON_EXTENSIONS) - 1

                records.append({
                    'file_extension': ext,
                    'ext_index': ext_idx,
                    'file_size_kb': round(size_kb, 2),
                    'has_text_content': has_text,
                    'byte_entropy': round(entropy, 4),
                    'is_sqlite': is_sqlite,
                    'is_json': is_json,
                    'has_media_signature': has_media,
                    'word_count': word_count,
                    'label': category
                })

        return pd.DataFrame(records)

    def extract_features_from_file(self, file_path: str) -> dict:
        """Extract numerical features from an actual file on disk."""
        if not os.path.exists(file_path):
            return {
                'ext_index': len(COMMON_EXTENSIONS) - 1,
                'file_size_kb': 0.0,
                'has_text_content': 0,
                'byte_entropy': 0.0,
                'is_sqlite': 0,
                'is_json': 0,
                'has_media_signature': 0,
                'word_count': 0
            }

        size_bytes = os.path.getsize(file_path)
        size_kb = round(size_bytes / 1024.0, 2)
        _, ext = os.path.splitext(file_path)
        ext = ext.lower()
        ext_idx = COMMON_EXTENSIONS.index(ext) if ext in COMMON_EXTENSIONS else len(COMMON_EXTENSIONS) - 1

        is_sqlite = 0
        has_media = 0
        is_json = 0
        has_text = 0
        word_count = 0
        entropy = 0.0

        try:
            with open(file_path, 'rb') as f:
                header = f.read(512)
                f.seek(0)
                data_sample = f.read(65536)
                entropy = calculate_entropy(data_sample)

            if header.startswith(b'SQLite'):
                is_sqlite = 1
            if header.startswith(b'\xff\xd8\xff') or header.startswith(b'\x89PNG') or header.startswith(b'GIF8') or b'ftyp' in header[:32]:
                has_media = 1

            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as tf:
                    text_sample = tf.read(32768)
                    words = text_sample.split()
                    word_count = len(words)
                    if word_count > 5:
                        has_text = 1
                    cleaned = text_sample.strip()
                    if cleaned.startswith('{') or cleaned.startswith('['):
                        is_json = 1
            except Exception:
                pass

        except Exception as e:
            logger.warning(f"Error reading file {file_path} for features: {e}")

        return {
            'ext_index': ext_idx,
            'file_size_kb': size_kb,
            'has_text_content': has_text,
            'byte_entropy': entropy,
            'is_sqlite': is_sqlite,
            'is_json': is_json,
            'has_media_signature': has_media,
            'word_count': word_count
        }

    def train_models(self, dataset: pd.DataFrame = None) -> dict:
        """Trains file-level RandomForestClassifier and saves to rf_model.pkl."""
        if dataset is None or len(dataset) == 0:
            dataset = self.generate_synthetic_dataset(500)

        X = dataset[self.feature_columns]
        y = dataset['label']

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )

        rf = RandomForestClassifier(n_estimators=100, random_state=42, max_depth=12)
        rf.fit(X_train, y_train)
        self.rf_model = rf

        joblib.dump(rf, self.rf_model_path)
        logger.info(f"RandomForest model saved to {self.rf_model_path}")

        # Train message model as well
        self.train_message_classifier()

        metrics = self.evaluate_models(X_test, y_test)
        return metrics

    def evaluate_models(self, X_test, y_test, db_session=None) -> dict:
        """Calculates accuracy, precision, recall, f1 on file classification test set."""
        if self.rf_model is None:
            self.load_models()

        y_pred = self.rf_model.predict(X_test)
        acc = accuracy_score(y_test, y_pred)
        prec, rec, f1, _ = precision_recall_fscore_support(y_test, y_pred, average='weighted', zero_division=0)
        macro_prec, macro_rec, macro_f1, _ = precision_recall_fscore_support(y_test, y_pred, average='macro', zero_division=0)
        cm = confusion_matrix(y_test, y_pred, labels=self.categories).tolist()

        metrics = {
            'accuracy': round(float(acc), 4),
            'precision': round(float(prec), 4),
            'recall': round(float(rec), 4),
            'f1': round(float(f1), 4),
            'macro_f1': round(float(macro_f1), 4),
            'confusion_matrix': cm,
            'categories': self.categories
        }

        if db_session is not None:
            try:
                import uuid
                from app.models.models import MLModel
                ml_record = MLModel(
                    id=str(uuid.uuid4()),
                    name="ArtifactClassifier-RF",
                    version="1.0.0",
                    model_type="classifier",
                    algorithm="RandomForest",
                    model_path=self.rf_model_path,
                    accuracy=metrics['accuracy'],
                    precision=metrics['precision'],
                    recall=metrics['recall'],
                    f1_score=metrics['f1'],
                    training_samples=len(X_test) * 5,
                    is_active=True,
                    trained_at=datetime.utcnow(),
                    created_at=datetime.utcnow()
                )
                db_session.add(ml_record)
                db_session.commit()
            except Exception as e:
                logger.warning(f"Failed to record MLModel metrics in DB: {e}")

        return metrics

    def load_models(self):
        """Load trained file models from disk if present, else train on synthetic data."""
        if os.path.exists(self.rf_model_path):
            try:
                self.rf_model = joblib.load(self.rf_model_path)
                logger.info("Successfully loaded RandomForest model from disk")
            except Exception as e:
                logger.warning(f"Error loading RF model from disk: {e}. Retraining...")
                self.train_models()
        else:
            self.train_models()

        self.load_message_classifier()

    def explain_prediction(self, features: dict, prediction: str) -> dict:
        """Feature importance attribution for file classification."""
        if self.rf_model is None:
            self.load_models()

        importances = self.rf_model.feature_importances_
        feature_scores = {}
        for feat_name, imp in zip(self.feature_columns, importances):
            val = features.get(feat_name, 0)
            feature_scores[feat_name] = round(float(imp * (1.0 if val else 0.5)), 4)

        sorted_feats = sorted(feature_scores.items(), key=lambda x: x[1], reverse=True)[:5]
        return dict(sorted_feats)

    def predict(self, file_path: str, db_session=None, evidence_file_id: str = None) -> dict:
        """Predicts file-level artifact category from disk features."""
        if self.rf_model is None:
            self.load_models()

        features = self.extract_features_from_file(file_path)
        feature_df = pd.DataFrame([features])[self.feature_columns]

        predicted_category = self.rf_model.predict(feature_df)[0]
        probabilities = self.rf_model.predict_proba(feature_df)[0]
        class_idx = list(self.rf_model.classes_).index(predicted_category)
        confidence = round(float(probabilities[class_idx]), 4)

        explanation = self.explain_prediction(features, predicted_category)

        return {
            'predicted_category': str(predicted_category),
            'confidence': confidence,
            'features': features,
            'model_used': 'RandomForestClassifier_v1',
            'explanation': explanation,
            'probabilities': {
                cls_name: round(float(prob), 4)
                for cls_name, prob in zip(self.rf_model.classes_, probabilities)
            }
        }

    # -----------------------------------------------------------------------
    # Message Classification & Explainable AI (XAI)
    # -----------------------------------------------------------------------

    def train_message_classifier(self, corpus: list = None, db_session=None) -> dict:
        """
        Trains TF-IDF + LogisticRegression model on corporate communications corpus.
        Saves models to msg_tfidf_vectorizer.pkl and msg_lr_model.pkl.
        """
        if corpus is None or len(corpus) == 0:
            corpus = MESSAGE_TRAINING_CORPUS

        texts = [item[0] for item in corpus]
        labels = [item[1] for item in corpus]

        tfidf = TfidfVectorizer(
            ngram_range=(1, 2),
            stop_words='english',
            sublinear_tf=True,
            min_df=1,
            max_features=1000
        )
        X_vec = tfidf.fit_transform(texts)

        lr = LogisticRegression(
            C=1.0,
            max_iter=500,
            random_state=42,
            class_weight='balanced'
        )
        lr.fit(X_vec, labels)

        self.msg_tfidf = tfidf
        self.msg_lr = lr

        joblib.dump(tfidf, self.msg_tfidf_path)
        joblib.dump(lr, self.msg_lr_path)
        logger.info(f"Trained message classifier saved to {self.msg_lr_path}")

        # Compute internal cross-validation / training performance
        y_pred = lr.predict(X_vec)
        acc = accuracy_score(labels, y_pred)
        prec, rec, f1, _ = precision_recall_fscore_support(labels, y_pred, average='weighted', zero_division=0)

        metrics = {
            'accuracy': round(float(acc), 4),
            'precision': round(float(prec), 4),
            'recall': round(float(rec), 4),
            'f1': round(float(f1), 4),
            'categories': list(lr.classes_),
            'samples': len(corpus)
        }

        if db_session is not None:
            try:
                import uuid
                from app.models.models import MLModel
                ml_record = MLModel(
                    id=str(uuid.uuid4()),
                    name="ForensicInsiderThreatClassifier",
                    version="2.0.0",
                    model_type="nlp_classifier",
                    algorithm="TFIDF_LogisticRegression",
                    model_path=self.msg_lr_path,
                    accuracy=metrics['accuracy'],
                    precision=metrics['precision'],
                    recall=metrics['recall'],
                    f1_score=metrics['f1'],
                    training_samples=len(corpus),
                    is_active=True,
                    trained_at=datetime.utcnow(),
                    created_at=datetime.utcnow()
                )
                db_session.add(ml_record)
                db_session.commit()
            except Exception as e:
                logger.warning(f"Failed to record message classifier in MLModel: {e}")

        return metrics

    def load_message_classifier(self):
        """Loads message classifier models from disk if present, else trains fresh models."""
        if os.path.exists(self.msg_lr_path) and os.path.exists(self.msg_tfidf_path):
            try:
                self.msg_lr = joblib.load(self.msg_lr_path)
                self.msg_tfidf = joblib.load(self.msg_tfidf_path)
                logger.info("Successfully loaded message classifier from disk")
                return
            except Exception as e:
                logger.warning(f"Error loading message classifier: {e}. Retraining...")

        self.train_message_classifier()

    def predict_message(self, text: str, metadata: dict = None) -> dict:
        """
        Classifies an extracted message for corporate insider threat investigation.
        Provides mathematical linear feature attribution (TF-IDF * model weights)
        and forensically sound explanations distinguishing indicators from intent.
        """
        if self.msg_lr is None or self.msg_tfidf is None:
            self.load_message_classifier()

        clean_text = (text or '').strip()
        if not clean_text or len(clean_text) < 2:
            return {
                'predicted_category': 'Unknown / Requires analyst review',
                'confidence': 0.50,
                'scores': {'Unknown / Requires analyst review': 0.50},
                'feature_importance': [],
                'explanation_method': 'text_length_heuristic',
                'explanation': 'Message text is empty or contains insufficient alphanumeric content for automated NLP analysis.',
                'model_name': 'TFIDF_LogisticRegression_InsiderThreat',
                'model_version': '2.0.0'
            }

        try:
            vec = self.msg_tfidf.transform([clean_text])
            probabilities = self.msg_lr.predict_proba(vec)[0]
            classes = list(self.msg_lr.classes_)

            class_scores = {
                cls_name: round(float(prob), 4)
                for cls_name, prob in zip(classes, probabilities)
            }

            best_idx = int(np.argmax(probabilities))
            predicted_class = classes[best_idx]
            confidence = round(float(probabilities[best_idx]), 4)

            # Assign to Unknown if model confidence is below threshold
            if confidence < 0.38:
                predicted_class = 'Unknown / Requires analyst review'

            # Mathematical Explainability: Linear attribution via TF-IDF * Coefficient
            # Formula: Attribution(feature_i, class_c) = TF-IDF(i) * Coefficient(c, i)
            feature_names = self.msg_tfidf.get_feature_names_out()
            positive_features = []
            negative_features = []
            all_features = []
            alternative_categories = []

            if hasattr(self.msg_lr, 'coef_'):
                # Use best_idx (the highest probability class index in msg_lr)
                coef = self.msg_lr.coef_[best_idx]
                nz_indices = vec.indices
                nz_data = vec.data

                for idx, tfidf_val in zip(nz_indices, nz_data):
                    coef_val = float(coef[idx])
                    tfidf_f = float(tfidf_val)
                    weight = round(tfidf_f * coef_val, 4)
                    term = feature_names[idx]
                    feat_dict = {
                        'token': term,
                        'feature': term,
                        'weight': weight,
                        'score': round(abs(weight), 4),
                        'tfidf': round(tfidf_f, 4),
                        'coefficient': round(coef_val, 4),
                        'contribution': 'positive' if weight > 0 else ('negative' if weight < 0 else 'neutral')
                    }
                    all_features.append(feat_dict)
                    if weight > 0:
                        positive_features.append(feat_dict)
                    elif weight < 0:
                        negative_features.append(feat_dict)

                positive_features.sort(key=lambda x: x['weight'], reverse=True)
                negative_features.sort(key=lambda x: x['weight'])  # most negative first
                all_features.sort(key=lambda x: abs(x['weight']), reverse=True)

                # Alternative categories attribution
                for c_idx, c_name in enumerate(classes):
                    if c_idx == best_idx:
                        continue
                    c_prob = round(float(probabilities[c_idx]), 4)
                    c_coef = self.msg_lr.coef_[c_idx]
                    c_tokens = []
                    for idx, tfidf_val in zip(nz_indices, nz_data):
                        c_weight = round(float(tfidf_val) * float(c_coef[idx]), 4)
                        if c_weight > 0:
                            c_tokens.append({
                                'token': feature_names[idx],
                                'feature': feature_names[idx],
                                'weight': c_weight,
                                'score': c_weight,
                                'tfidf': round(float(tfidf_val), 4),
                                'coefficient': round(float(c_coef[idx]), 4)
                            })
                    c_tokens.sort(key=lambda x: x['weight'], reverse=True)
                    alternative_categories.append({
                        'category': c_name,
                        'probability': c_prob,
                        'score': c_prob,
                        'top_contributing_features': c_tokens[:5]
                    })
                alternative_categories.sort(key=lambda x: x['probability'], reverse=True)

            # Combined feature importance list for standard interfaces (prioritizing top positive & negative)
            feature_importance_list = positive_features[:5] if positive_features else all_features[:5]

            # Generate defensive, forensic explanation text
            top_terms_str = ', '.join([f"'{f['feature']}' (+{f['weight']})" for f in positive_features[:4]])
            if not top_terms_str:
                top_terms_str = 'linguistic baseline'

            if predicted_class == 'Normal / Benign communication':
                explanation_text = (
                    f"Classified as 'Normal / Benign communication' with {confidence * 100:.1f}% confidence. "
                    f"Contributing features: {top_terms_str}. "
                    f"Message exhibits standard collaborative business vocabulary with no threat indicators."
                )
            elif predicted_class == 'Suspicious communication':
                explanation_text = (
                    f"Classified as 'Suspicious communication' with {confidence * 100:.1f}% confidence. "
                    f"Detected indicator tokens: {top_terms_str}. "
                    f"Flagged for examiner review; serves as an evidentiary correlation indicator and does not prove illicit intent."
                )
            elif predicted_class == 'Potential data leakage indicators':
                explanation_text = (
                    f"Classified as 'Potential data leakage indicators' with {confidence * 100:.1f}% confidence. "
                    f"Contributing tokens: {top_terms_str}. "
                    f"References restricted document transfer or external data movement requiring forensic timeline correlation."
                )
            elif predicted_class == 'Policy violation indicators':
                explanation_text = (
                    f"Classified as 'Policy violation indicators' with {confidence * 100:.1f}% confidence. "
                    f"Contributing tokens: {top_terms_str}. "
                    f"Contains language indicative of credential sharing or security boundary circumvention."
                )
            else:
                explanation_text = (
                    f"Classified as 'Unknown / Requires analyst review' with {confidence * 100:.1f}% confidence. "
                    f"Inference uncertainty requires manual investigator contextualization."
                )

            return {
                'predicted_category': predicted_class,
                'confidence': confidence,
                'scores': class_scores,
                'feature_importance': feature_importance_list,
                'positive_features': positive_features,
                'negative_features': negative_features,
                'all_features': all_features,
                'alternative_categories': alternative_categories,
                'explanation_method': 'tfidf_linear_attribution',
                'explanation': explanation_text,
                'model_name': 'TFIDF_LogisticRegression_InsiderThreat',
                'model_version': '2.0.0',
                'is_fallback': False
            }

        except Exception as e:
            logger.exception(f"Error during message classification: {e}")
            return fallback_rule_classify(clean_text)


def fallback_rule_classify(text: str) -> dict:
    """Documented deterministic fallback classifier for resilience."""
    lower = (text or '').lower()
    leak_kw = ['confidential', 'audit', 'secret', 'proprietary', 'exfiltrat', 'leak', 'dump', 'database']
    susp_kw = ['delete', 'chat history', 'untraceable', 'burner', 'offline', 'external contact', 'off company']
    policy_kw = ['passcode', 'password', 'credentials', 'root', 'admin', 'bypass', 'disable', 'firewall']

    leak_hits = [k for k in leak_kw if k in lower]
    susp_hits = [k for k in susp_kw if k in lower]
    policy_hits = [k for k in policy_kw if k in lower]

    if leak_hits:
        cat = 'Potential data leakage indicators'
        terms = leak_hits
    elif policy_hits:
        cat = 'Policy violation indicators'
        terms = policy_hits
    elif susp_hits:
        cat = 'Suspicious communication'
        terms = susp_hits
    else:
        cat = 'Normal / Benign communication'
        terms = ['business collaboration syntax']

    return {
        'predicted_category': cat,
        'confidence': 0.85 if terms != ['business collaboration syntax'] else 0.90,
        'scores': {cat: 0.85},
        'feature_importance': [{'token': t, 'feature': t, 'weight': 0.85, 'score': 0.85} for t in terms],
        'explanation_method': 'fallback_rule_based',
        'explanation': f"[FALLBACK RULE] Classified as '{cat}' based on indicator keywords: {', '.join(terms)}.",
        'model_name': 'RuleBasedFallbackClassifier',
        'model_version': '1.0.0'
    }


# Global classifier singleton
_classifier_instance = None


def get_classifier() -> ArtifactClassifier:
    """Returns singleton instance of ArtifactClassifier with models loaded."""
    global _classifier_instance
    if _classifier_instance is None:
        _classifier_instance = ArtifactClassifier()
        _classifier_instance.load_models()
    return _classifier_instance


def classify_message(text: str, metadata: dict = None) -> dict:
    """Module-level entrypoint for classifying an individual message string."""
    clf = get_classifier()
    return clf.predict_message(text, metadata=metadata)
