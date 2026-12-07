import pandas as pd
from sklearn.neighbors import KNeighborsClassifier

df = pd.DataFrame({
    "speed": [2, 3, 4, 5, 6, 7, 8],
    "strength": [3, 4, 5, 6, 5, 5, 5],
    "level": ["Beginner", "Beginner", "Beginner", "Beginner", "Advanced", "Advanced", "Beginner"],
})

new_player = pd.DataFrame({"speed": [9], "strength": [5]})

#a
X = df[["speed", "strength"]]
y = df["level"]

#b
knn_1 = KNeighborsClassifier(n_neighbors=1)
knn_1.fit(X, y)
pred_1 = knn_1.predict(new_player)[0]

#c
knn_3 = KNeighborsClassifier(n_neighbors=3)
knn_3.fit(X, y)
pred_3 = knn_3.predict(new_player)[0]


knn_5 = KNeighborsClassifier(n_neighbors=5)
knn_5.fit(X, y)
pred_5 = knn_5.predict(new_player)[0]

#d
print(f"K=1: {pred_1}")
print(f"K=3: {pred_3}")
print(f"K=5: {pred_5}")
