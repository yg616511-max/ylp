#!/bin/bash
# Icon generation script for Flutter Flavors
# Requires: imagemagick (convert) and inkscape or rsvg-convert

set -e

FRONTEND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CUSTOMER_SVG="$FRONTEND_DIR/assets/icons/customer/icon.svg"
ADMIN_SVG="$FRONTEND_DIR/assets/icons/admin/icon.svg"

echo "Generating app icons for Flutter Flavors..."

# Check for conversion tools
if command -v inkscape &> /dev/null; then
    CONVERTER="inkscape"
elif command -v rsvg-convert &> /dev/null; then
    CONVERTER="rsvg-convert"
elif command -v convert &> /dev/null; then
    CONVERTER="imagemagick"
else
    echo "ERROR: No SVG converter found. Please install inkscape, rsvg-convert, or imagemagick."
    echo "On Ubuntu: sudo apt-get install inkscape"
    echo "On macOS: brew install inkscape"
    exit 1
fi

echo "Using converter: $CONVERTER"

# Function to convert SVG to PNG
convert_svg() {
    local svg_file=$1
    local png_file=$2
    local size=$3

    case $CONVERTER in
        inkscape)
            inkscape "$svg_file" --export-type=png --export-filename="$png_file" -w "$size" -h "$size"
            ;;
        rsvg-convert)
            rsvg-convert -w "$size" -h "$size" "$svg_file" -o "$png_file"
            ;;
        imagemagick)
            convert -background none -resize "${size}x${size}" "$svg_file" "$png_file"
            ;;
    esac
}

# Generate customer icons
echo "Generating customer icons..."
for size in 48 72 96 144 192 512; do
    convert_svg "$CUSTOMER_SVG" "$FRONTEND_DIR/android/app/src/customer/res/mipmap-${size}dpi/ic_launcher.png" "$size"
    convert_svg "$CUSTOMER_SVG" "$FRONTEND_DIR/android/app/src/customer/res/mipmap-${size}dpi/ic_launcher_round.png" "$size"
done

# Generate customer adaptive icon foreground (108dp for adaptive icon)
convert_svg "$CUSTOMER_SVG" "$FRONTEND_DIR/android/app/src/customer/res/drawable/ic_launcher_foreground.xml" 432

# Generate admin icons
echo "Generating admin icons..."
for size in 48 72 96 144 192 512; do
    convert_svg "$ADMIN_SVG" "$FRONTEND_DIR/android/app/src/admin/res/mipmap-${size}dpi/ic_launcher.png" "$size"
    convert_svg "$ADMIN_SVG" "$FRONTEND_DIR/android/app/src/admin/res/mipmap-${size}dpi/ic_launcher_round.png" "$size"
done

# Generate admin adaptive icon foreground
convert_svg "$ADMIN_SVG" "$FRONTEND_DIR/android/app/src/admin/res/drawable/ic_launcher_foreground.xml" 432

# Generate iOS icons (AppIcon.appiconset)
echo "Generating iOS icons..."
CUSTOMER_IOS_DIR="$FRONTEND_DIR/ios/Runner/Assets.xcassets/AppIcon-Customer.appiconset"
ADMIN_IOS_DIR="$FRONTEND_DIR/ios/Runner/Assets.xcassets/AppIcon-Admin.appiconset"

mkdir -p "$CUSTOMER_IOS_DIR"
mkdir -p "$ADMIN_IOS_DIR"

# iOS icon sizes
declare -A IOS_SIZES=(
    ["20"]="20x20@1x"
    ["40"]="20x20@2x"
    ["60"]="20x20@3x"
    ["29"]="29x29@1x"
    ["58"]="29x29@2x"
    ["87"]="29x29@3x"
    ["40"]="40x40@1x"
    ["80"]="40x40@2x"
    ["120"]="40x40@3x"
    ["50"]="50x50@1x"
    ["100"]="50x50@2x"
    ["60"]="60x60@1x"
    ["120"]="60x60@2x"
    ["180"]="60x60@3x"
    ["76"]="76x76@1x"
    ["152"]="76x76@2x"
    ["167"]="83.5x83.5@2x"
    ["1024"]="1024x1024@1x"
)

for size in "${!IOS_SIZES[@]}"; do
    name="${IOS_SIZES[$size]}"
    convert_svg "$CUSTOMER_SVG" "$CUSTOMER_IOS_DIR/Icon-$name.png" "$size"
    convert_svg "$ADMIN_SVG" "$ADMIN_IOS_DIR/Icon-$name.png" "$size"
done

# Create Contents.json for iOS
cat > "$CUSTOMER_IOS_DIR/Contents.json" <<'EOF'
{
  "images" : [
    {"idiom":"iphone","scale":"1x","size":"20x20","filename":"Icon-20x20@1x.png"},
    {"idiom":"iphone","scale":"2x","size":"20x20","filename":"Icon-20x20@2x.png"},
    {"idiom":"iphone","scale":"3x","size":"20x20","filename":"Icon-20x20@3x.png"},
    {"idiom":"iphone","scale":"1x","size":"29x29","filename":"Icon-29x29@1x.png"},
    {"idiom":"iphone","scale":"2x","size":"29x29","filename":"Icon-29x29@2x.png"},
    {"idiom":"iphone","scale":"3x","size":"29x29","filename":"Icon-29x29@3x.png"},
    {"idiom":"iphone","scale":"1x","size":"40x40","filename":"Icon-40x40@1x.png"},
    {"idiom":"iphone","scale":"2x","size":"40x40","filename":"Icon-40x40@2x.png"},
    {"idiom":"iphone","scale":"3x","size":"40x40","filename":"Icon-40x40@3x.png"},
    {"idiom":"iphone","scale":"1x","size":"50x50","filename":"Icon-50x50@1x.png"},
    {"idiom":"iphone","scale":"2x","size":"50x50","filename":"Icon-50x50@2x.png"},
    {"idiom":"iphone","scale":"1x","size":"60x60","filename":"Icon-60x60@1x.png"},
    {"idiom":"iphone","scale":"2x","size":"60x60","filename":"Icon-60x60@2x.png"},
    {"idiom":"iphone","scale":"3x","size":"60x60","filename":"Icon-60x60@3x.png"},
    {"idiom":"ipad","scale":"1x","size":"20x20","filename":"Icon-20x20@1x.png"},
    {"idiom":"ipad","scale":"2x","size":"20x20","filename":"Icon-20x20@2x.png"},
    {"idiom":"ipad","scale":"1x","size":"29x29","filename":"Icon-29x29@1x.png"},
    {"idiom":"ipad","scale":"2x","size":"29x29","filename":"Icon-29x29@2x.png"},
    {"idiom":"ipad","scale":"1x","size":"40x40","filename":"Icon-40x40@1x.png"},
    {"idiom":"ipad","scale":"2x","size":"40x40","filename":"Icon-40x40@2x.png"},
    {"idiom":"ipad","scale":"1x","size":"50x50","filename":"Icon-50x50@1x.png"},
    {"idiom":"ipad","scale":"2x","size":"50x50","filename":"Icon-50x50@2x.png"},
    {"idiom":"ipad","scale":"1x","size":"76x76","filename":"Icon-76x76@1x.png"},
    {"idiom":"ipad","scale":"2x","size":"76x76","filename":"Icon-76x76@2x.png"},
    {"idiom":"ipad","scale":"2x","size":"83.5x83.5","filename":"Icon-83.5x83.5@2x.png"},
    {"idiom":"ios-marketing","scale":"1x","size":"1024x1024","filename":"Icon-1024x1024@1x.png"}
  ],
  "info" : {"version":1,"author":"xcode"}
}
EOF

cat > "$ADMIN_IOS_DIR/Contents.json" <<'EOF'
{
  "images" : [
    {"idiom":"iphone","scale":"1x","size":"20x20","filename":"Icon-20x20@1x.png"},
    {"idiom":"iphone","scale":"2x","size":"20x20","filename":"Icon-20x20@2x.png"},
    {"idiom":"iphone","scale":"3x","size":"20x20","filename":"Icon-20x20@3x.png"},
    {"idiom":"iphone","scale":"1x","size":"29x29","filename":"Icon-29x29@1x.png"},
    {"idiom":"iphone","scale":"2x","size":"29x29","filename":"Icon-29x29@2x.png"},
    {"idiom":"iphone","scale":"3x","size":"29x29","filename":"Icon-29x29@3x.png"},
    {"idiom":"iphone","scale":"1x","size":"40x40","filename":"Icon-40x40@1x.png"},
    {"idiom":"iphone","scale":"2x","size":"40x40","filename":"Icon-40x40@2x.png"},
    {"idiom":"iphone","scale":"3x","size":"40x40","filename":"Icon-40x40@3x.png"},
    {"idiom":"iphone","scale":"1x","size":"50x50","filename":"Icon-50x50@1x.png"},
    {"idiom":"iphone","scale":"2x","size":"50x50","filename":"Icon-50x50@2x.png"},
    {"idiom":"iphone","scale":"1x","size":"60x60","filename":"Icon-60x60@1x.png"},
    {"idiom":"iphone","scale":"2x","size":"60x60","filename":"Icon-60x60@2x.png"},
    {"idiom":"iphone","scale":"3x","size":"60x60","filename":"Icon-60x60@3x.png"},
    {"idiom":"ipad","scale":"1x","size":"20x20","filename":"Icon-20x20@1x.png"},
    {"idiom":"ipad","scale":"2x","size":"20x20","filename":"Icon-20x20@2x.png"},
    {"idiom":"ipad","scale":"1x","size":"29x29","filename":"Icon-29x29@1x.png"},
    {"idiom":"ipad","scale":"2x","size":"29x29","filename":"Icon-29x29@2x.png"},
    {"idiom":"ipad","scale":"1x","size":"40x40","filename":"Icon-40x40@1x.png"},
    {"idiom":"ipad","scale":"2x","size":"40x40","filename":"Icon-40x40@2x.png"},
    {"idiom":"ipad","scale":"1x","size":"50x50","filename":"Icon-50x50@1x.png"},
    {"idiom":"ipad","scale":"2x","size":"50x50","filename":"Icon-50x50@2x.png"},
    {"idiom":"ipad","scale":"1x","size":"76x76","filename":"Icon-76x76@1x.png"},
    {"idiom":"ipad","scale":"2x","size":"76x76","filename":"Icon-76x76@2x.png"},
    {"idiom":"ipad","scale":"2x","size":"83.5x83.5","filename":"Icon-83.5x83.5@2x.png"},
    {"idiom":"ios-marketing","scale":"1x","size":"1024x1024","filename":"Icon-1024x1024@1x.png"}
  ],
  "info" : {"version":1,"author":"xcode"}
}
EOF

echo "Icon generation complete!"
echo ""
echo "Next steps:"
echo "1. Run 'flutter pub get' to refresh assets"
echo "2. Build with: flutter build apk --release --flavor customer --target lib/main_customer.dart"
echo "3. Build with: flutter build apk --release --flavor admin --target lib/main_admin.dart"