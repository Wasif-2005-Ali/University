import os
import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

df = pd.DataFrame({
    "sweetness": [2, 3, 3, 4, 4, 5, 3, 4, 6, 7, 7, 8, 8, 9, 6, 7, 5, 6, 7, 8, 8, 9, 7, 6],
    "sourness": [9, 8, 7, 8, 7, 6, 9, 6, 3, 2, 3, 2, 1, 1, 4, 3, 4, 3, 2, 3, 2, 1, 4, 2],
    "weight_g": [
        85, 90, 100, 110, 95, 105, 115, 120,
        140, 150, 155, 160, 170, 180, 135, 145,
        170, 190, 200, 210, 220, 230, 195, 185,
    ],
    "fruit": ["Lemon"] * 8 + ["Orange"] * 8 + ["Apple"] * 8,
})

# (a) Features and target with stratified train/test split
X = df[["sweetness", "sourness", "weight_g"]]
y = df["fruit"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.25, random_state=42, stratify=y
)

# (b) Train Decision Tree Classifier and evaluate
model = DecisionTreeClassifier(max_depth=3, random_state=42)
model.fit(X_train, y_train)

y_pred = model.predict(X_test)
accuracy = accuracy_score(y_test, y_pred) * 100
labels_order = ["Apple", "Lemon", "Orange"]
cm = confusion_matrix(y_test, y_pred, labels=labels_order)

print(f"Test Accuracy: {accuracy:.2f}%")
print("Confusion Matrix (rows/cols: Apple, Lemon, Orange):")
print(cm)

# Save model and test accuracy together in model/model.joblib
os.makedirs("model", exist_ok=True)
joblib.dump({"model": model, "accuracy": accuracy}, "model/model.joblib")
print("Saved model and accuracy to model/model.joblib")