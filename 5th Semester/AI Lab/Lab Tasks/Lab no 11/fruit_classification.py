import pandas as pd
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier

df = pd.DataFrame({
    "sweetness": [2, 3, 3, 4, 4, 5, 6, 7, 7, 8, 8, 9],
    "sourness": [9, 8, 7, 8, 7, 6, 3, 2, 3, 2, 1, 1],
    "fruit": ["Lemon"] * 6 + ["Orange"] * 6,
})

#a
X = df[["sweetness", "sourness"]]
y = df["fruit"]

#b
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.25, random_state=42, stratify=y
)
print(f"train: {X_train.shape} test: {X_test.shape}")

#c
knn = KNeighborsClassifier(n_neighbors=3)
knn.fit(X_train, y_train)

#d
y_pred = knn.predict(X_test)
print("Actual:", y_test.tolist())
print("Predicted:", y_pred.tolist())

accuracy = accuracy_score(y_test, y_pred) * 100
print(f"Accuracy: {accuracy:.2f}%")

#e
new_fruit = pd.DataFrame({"sweetness": [8], "sourness": [3]})
predicted_fruit = knn.predict(new_fruit)[0]
print(f"Predicted fruit: {predicted_fruit}")