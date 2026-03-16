import numpy as np
import pickle
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score


def generate_dataset(n_samples=2000):
    np.random.seed(42)
    X, y = [], []

    for _ in range(n_samples):
        label = np.random.choice([0, 1, 2], p=[0.35, 0.40, 0.25])

        if label == 0:
            screen_time       = np.random.uniform(0.5, 3.0)
            app_opens         = np.random.uniform(5, 30)
            night_usage       = np.random.uniform(0, 0.5)
            social_media_time = np.random.uniform(0, 1.0)
            notifications     = np.random.uniform(5, 40)
            longest_session   = np.random.uniform(5, 60)
        elif label == 1:
            screen_time       = np.random.uniform(3.0, 6.5)
            app_opens         = np.random.uniform(30, 80)
            night_usage       = np.random.uniform(0.5, 1.5)
            social_media_time = np.random.uniform(1.0, 3.0)
            notifications     = np.random.uniform(40, 100)
            longest_session   = np.random.uniform(60, 150)
        else:
            screen_time       = np.random.uniform(6.5, 14.0)
            app_opens         = np.random.uniform(80, 150)
            night_usage       = np.random.uniform(1.5, 5.0)
            social_media_time = np.random.uniform(3.0, 8.0)
            notifications     = np.random.uniform(100, 200)
            longest_session   = np.random.uniform(150, 300)

        noise = np.random.normal(0, 0.05, 6)
        X.append([
            max(0, screen_time        + noise[0]),
            max(0, app_opens          + noise[1] * 5),
            max(0, night_usage        + noise[2]),
            max(0, social_media_time  + noise[3]),
            max(0, notifications      + noise[4] * 10),
            max(5, longest_session    + noise[5] * 10),
        ])
        y.append(label)

    return np.array(X), np.array(y)


def train_and_save_model(save_path="addiction_model.pkl"):
    print("Generating dataset...")
    X, y = generate_dataset(2000)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled  = scaler.transform(X_test)

    print("Training Random Forest model...")
    model = RandomForestClassifier(
        n_estimators=200,
        max_depth=10,
        min_samples_split=5,
        random_state=42,
        class_weight="balanced",
    )
    model.fit(X_train_scaled, y_train)

    y_pred = model.predict(X_test_scaled)
    acc    = accuracy_score(y_test, y_pred)
    print(f"Model Accuracy: {acc * 100:.2f}%")
    print(classification_report(y_test, y_pred,
                                target_names=["Low", "Medium", "High"]))

    with open(save_path, "wb") as f:
        pickle.dump({"model": model, "scaler": scaler}, f)
    print(f"Model saved → {save_path}")
    return model, scaler


if __name__ == "__main__":
    train_and_save_model()
