
from pathlib import Path
from PIL import Image
import sys

BASE_DIR = Path(__file__).resolve().parent
SOURCE = BASE_DIR / "icon.png"
TRAY_SOURCE = BASE_DIR / "icon-tray.png"

SIZES = [16, 24, 32, 48, 64, 128, 256]


def make_square(image):
    """Fit the image into a transparent square without cropping it."""
    image = image.convert("RGBA")

    width, height = image.size
    side = max(width, height)

    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    x = (side - width) // 2
    y = (side - height) // 2
    canvas.alpha_composite(image, (x, y))

    return canvas


def main():
    if not SOURCE.exists():
        print("ERROR: icon.png was not found in the project folder.")
        sys.exit(1)

    original = make_square(Image.open(SOURCE))

    # Export individual application icon sizes.
    for size in SIZES:
        resized = original.resize(
            (size, size),
            Image.Resampling.LANCZOS
        )
        resized.save(BASE_DIR / f"icon-{size}.png", optimize=True)

    # Build the Windows multi-resolution ICO.
    ico_images = [
        original.resize((size, size), Image.Resampling.LANCZOS)
        for size in SIZES
    ]

    ico_images[-1].save(
        BASE_DIR / "icon.ico",
        format="ICO",
        sizes=[(size, size) for size in SIZES]
    )

    print("Created icon.ico and all application PNG sizes.")

    # Tray icons should use a separate simplified chip-and-ring image.
    if TRAY_SOURCE.exists():
        tray = make_square(Image.open(TRAY_SOURCE))

        for size in (16, 32):
            tray.resize(
                (size, size),
                Image.Resampling.LANCZOS
            ).save(
                BASE_DIR / f"tray-{size}.png",
                optimize=True
            )

        print("Created simplified tray icons: tray-16.png and tray-32.png.")
    else:
        print(
            "NOTE: icon-tray.png is missing. "
            "Tray variants were not generated because the full icon "
            "contains text that should be removed for small sizes."
        )


if __name__ == "__main__":
    main()
