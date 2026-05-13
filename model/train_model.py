import tensorflow as tf
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.applications import MobileNetV2
from tensorflow.keras.callbacks import EarlyStopping
from tensorflow.keras import layers, models
import os

# ──────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────
dataset_path = "../dataset/PlantVillage"
IMG_SIZE = (224, 224)
BATCH_SIZE = 32
EPOCHS = 25  # Increased from 5 — EarlyStopping will prevent over-training

# ──────────────────────────────────────────────
# 1. Data Augmentation (training set only)
# ──────────────────────────────────────────────
train_datagen = ImageDataGenerator(
    rescale=1.0 / 255,
    validation_split=0.2,
    rotation_range=30,       # randomly rotate ±30°
    zoom_range=0.2,          # randomly zoom in/out 20%
    horizontal_flip=True,    # randomly flip horizontally
    vertical_flip=False,     # plants are usually upright
    width_shift_range=0.2,   # shift left/right
    height_shift_range=0.2,  # shift up/down
    shear_range=0.15,        # slight shear distortion
    brightness_range=[0.8, 1.2],  # vary brightness
    fill_mode="nearest",
)

# Validation data should only be rescaled — no augmentation
val_datagen = ImageDataGenerator(
    rescale=1.0 / 255,
    validation_split=0.2,
)

train_data = train_datagen.flow_from_directory(
    dataset_path,
    target_size=IMG_SIZE,
    batch_size=BATCH_SIZE,
    class_mode="categorical",
    subset="training",
    shuffle=True,
)

val_data = val_datagen.flow_from_directory(
    dataset_path,
    target_size=IMG_SIZE,
    batch_size=BATCH_SIZE,
    class_mode="categorical",
    subset="validation",
    shuffle=False,  # keep order for consistent evaluation
)

# ──────────────────────────────────────────────
# 2. Build Model — MobileNetV2 + Dropout
# ──────────────────────────────────────────────
base_model = MobileNetV2(
    input_shape=(224, 224, 3),
    include_top=False,
    weights="imagenet",
)

# Fine-tune: Unfreeze the top 30 layers of MobileNetV2
base_model.trainable = True
for layer in base_model.layers[:-30]:
    layer.trainable = False  # keep earlier layers frozen

# Custom classification head with Dropout
x = base_model.output
x = layers.GlobalAveragePooling2D()(x)
x = layers.Dense(256, activation="relu")(x)
x = layers.Dropout(0.5)(x)  # 50% dropout to reduce overfitting
x = layers.Dense(128, activation="relu")(x)
x = layers.Dropout(0.3)(x)  # additional lighter dropout
output = layers.Dense(train_data.num_classes, activation="softmax")(x)

model = models.Model(inputs=base_model.input, outputs=output)

# Use a lower learning rate since we're fine-tuning pre-trained layers
model.compile(
    optimizer=tf.keras.optimizers.Adam(learning_rate=1e-4),
    loss="categorical_crossentropy",
    metrics=["accuracy"],
)

model.summary()

# ──────────────────────────────────────────────
# 3. Callbacks — EarlyStopping
# ──────────────────────────────────────────────
early_stop = EarlyStopping(
    monitor="val_loss",      # stop when validation loss stops improving
    patience=5,              # wait 5 epochs before stopping
    restore_best_weights=True,  # roll back to the best epoch
    verbose=1,
)

# ──────────────────────────────────────────────
# 4. Train
# ──────────────────────────────────────────────
print("\n" + "=" * 60)
print("  TRAINING STARTED")
print("=" * 60 + "\n")

history = model.fit(
    train_data,
    validation_data=val_data,
    epochs=EPOCHS,
    callbacks=[early_stop],
)

# ──────────────────────────────────────────────
# 5. Measure Accuracy — Training & Validation
# ──────────────────────────────────────────────
print("\n" + "=" * 60)
print("  TRAINING RESULTS (per epoch)")
print("=" * 60)

for epoch in range(len(history.history["accuracy"])):
    train_acc = history.history["accuracy"][epoch] * 100
    val_acc = history.history["val_accuracy"][epoch] * 100
    train_loss = history.history["loss"][epoch]
    val_loss = history.history["val_loss"][epoch]
    print(
        f"  Epoch {epoch + 1:2d}  |  "
        f"Train Acc: {train_acc:6.2f}%  |  Val Acc: {val_acc:6.2f}%  |  "
        f"Train Loss: {train_loss:.4f}  |  Val Loss: {val_loss:.4f}"
    )

# ──────────────────────────────────────────────
# 6. Evaluate on Validation Data — model.evaluate()
# ──────────────────────────────────────────────
print("\n" + "=" * 60)
print("  FINAL EVALUATION ON VALIDATION SET")
print("=" * 60)

val_loss, val_accuracy = model.evaluate(val_data, verbose=1)

print(f"\n  ✅ Final Validation Loss     : {val_loss:.4f}")
print(f"  ✅ Final Validation Accuracy  : {val_accuracy * 100:.2f}%")

# ──────────────────────────────────────────────
# 7. What does the accuracy mean?
# ──────────────────────────────────────────────
print("\n" + "=" * 60)
print("  WHAT DOES THIS ACCURACY MEAN?")
print("=" * 60)
print(f"""
  The validation accuracy of {val_accuracy * 100:.2f}% tells you how well the
  model performs on images it has NEVER seen during training.

  • Training accuracy  — how well the model memorised the training images.
  • Validation accuracy — how well the model generalises to new images.

  If training accuracy is much higher than validation accuracy, the model
  may be overfitting (memorising instead of learning). The Dropout layers
  and data augmentation added in this script help reduce that gap.

  A validation accuracy above ~85% is generally good for plant disease
  detection with {train_data.num_classes} classes.
""")

# ──────────────────────────────────────────────
# 8. Save Model
# ──────────────────────────────────────────────
os.makedirs("../outputs", exist_ok=True)
model.save("../outputs/model.h5")
print("  ✅ Model saved to  ../outputs/model.h5")
print("=" * 60 + "\n")