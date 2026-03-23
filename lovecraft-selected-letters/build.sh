#!/usr/bin/env bash
#
# build-epub.sh
# Creates an EPUB file with controlled file order using an array
#

set -euo pipefail

# =============================================
# CONFIGURATION
# =============================================

EPUB_NAME="lovecraft_selected_letters_1.epub"
EPUB_NAME_REL="../$EPUB_NAME"
SRC_FOLDER="lovecraft_selected_letters_1"

# Define the exact order of files here
# - First file MUST be "mimetype" (uncompressed)
# - Put files in the order you want them to appear in the ZIP
# - Use relative paths from the current directory
declare -a FILE_ORDER=(
    "mimetype"
    "META-INF/container.xml"
    "OEBPS/content.opf"
    "OEBPS/Text/cover.xhtml"
    "OEBPS/Text/FrontFlap.xhtml"
    "OEBPS/Text/TitlePage.xhtml"
    "OEBPS/Text/Preface.xhtml"
    "OEBPS/Text/HalfTitle.xhtml"
    "OEBPS/Text/Frontispiece.xhtml"
    "OEBPS/Text/Section0000.xhtml"
    "OEBPS/Text/Section0001.xhtml"
    "OEBPS/Text/Section0002.xhtml"
    "OEBPS/Text/Section0003.xhtml"
    "OEBPS/Text/Section0004.xhtml"
    "OEBPS/Text/Section0005.xhtml"
    "OEBPS/Text/Section0006.xhtml"
    "OEBPS/Text/Section0007.xhtml"
    "OEBPS/Text/Section0008.xhtml"
    "OEBPS/Text/Section0009.xhtml"
    "OEBPS/Text/Section0010.xhtml"
    "OEBPS/Text/Section0011.xhtml"
    "OEBPS/Text/Section0012.xhtml"
    "OEBPS/Text/Section0013.xhtml"
    "OEBPS/Text/Section0014.xhtml"
    "OEBPS/Text/Section0015.xhtml"
    "OEBPS/Text/Section0016.xhtml"
    "OEBPS/Text/Section0017.xhtml"
    "OEBPS/Text/Section0018.xhtml"
    "OEBPS/Text/Section0019.xhtml"
    "OEBPS/Text/Section0020.xhtml"
    "OEBPS/Text/Section0021.xhtml"
    "OEBPS/Text/Section0022.xhtml"
    "OEBPS/Text/Section0023.xhtml"
    "OEBPS/Text/Section0024.xhtml"
    "OEBPS/Text/Section0025.xhtml"
    "OEBPS/Text/Section0026.xhtml"
    "OEBPS/Text/Section0027.xhtml"
    "OEBPS/Text/Section0028.xhtml"
    "OEBPS/Text/Section0029.xhtml"
    "OEBPS/Text/Section0030.xhtml"
    "OEBPS/Text/Section0031.xhtml"
    "OEBPS/Text/Section0032.xhtml"
    "OEBPS/Text/Section0033.xhtml"
    "OEBPS/Text/Section0034.xhtml"
    "OEBPS/Text/Section0035.xhtml"
    "OEBPS/Text/Section0036.xhtml"
    "OEBPS/Text/Section0037.xhtml"
    "OEBPS/Text/Section0038.xhtml"
    "OEBPS/Text/Section0039.xhtml"
    "OEBPS/Text/Section0040.xhtml"
    "OEBPS/Text/Section0041.xhtml"
    "OEBPS/Text/Section0042.xhtml"
    "OEBPS/Text/Section0043.xhtml"
    "OEBPS/Text/Section0044.xhtml"
    "OEBPS/Text/Section0045.xhtml"
    "OEBPS/Text/Section0046.xhtml"
    "OEBPS/Text/Section0047.xhtml"
    "OEBPS/Text/Section0048.xhtml"
    "OEBPS/Text/Section0049.xhtml"
    "OEBPS/Text/Section0050.xhtml"
    "OEBPS/Text/Section0051.xhtml"
    "OEBPS/Text/Section0052.xhtml"
    "OEBPS/Text/Section0053.xhtml"
    "OEBPS/Text/Section0054.xhtml"
    "OEBPS/Text/Section0055.xhtml"
    "OEBPS/Text/Section0056.xhtml"
    "OEBPS/Text/Section0057.xhtml"
    "OEBPS/Text/Section0058.xhtml"
    "OEBPS/Text/Section0059.xhtml"
    "OEBPS/Text/PicSpecimenOfLetters1.xhtml"
    "OEBPS/Text/Section0060.xhtml"
    "OEBPS/Text/Section0061.xhtml"
    "OEBPS/Text/Section0062.xhtml"
    "OEBPS/Text/Section0063.xhtml"
    "OEBPS/Text/Section0064.xhtml"
    "OEBPS/Text/Section0065.xhtml"
    "OEBPS/Text/Section0066.xhtml"
    "OEBPS/Text/Section0067.xhtml"
    "OEBPS/Text/Section0068.xhtml"
    "OEBPS/Text/Section0069.xhtml"
    "OEBPS/Text/Section0070.xhtml"
    "OEBPS/Text/Section0071.xhtml"
    "OEBPS/Text/Section0072.xhtml"
    "OEBPS/Text/Section0073.xhtml"
    "OEBPS/Text/Section0074.xhtml"
    "OEBPS/Text/Section0075.xhtml"
    "OEBPS/Text/Section0076.xhtml"
    "OEBPS/Text/Section0077.xhtml"
    "OEBPS/Text/Section0078.xhtml"
    "OEBPS/Text/Section0079.xhtml"
    "OEBPS/Text/Section0080.xhtml"
    "OEBPS/Text/Section0081.xhtml"
    "OEBPS/Text/Section0082.xhtml"
    "OEBPS/Text/Section0083.xhtml"
    "OEBPS/Text/Section0084.xhtml"
    "OEBPS/Text/Section0085.xhtml"
    "OEBPS/Text/Section0086.xhtml"
    "OEBPS/Text/Section0087.xhtml"
    "OEBPS/Text/Section0088.xhtml"
    "OEBPS/Text/Section0089.xhtml"
    "OEBPS/Text/Section0090.xhtml"
    "OEBPS/Text/Section0091.xhtml"
    "OEBPS/Text/Section0092.xhtml"
    "OEBPS/Text/Section0093.xhtml"
    "OEBPS/Text/Section0094.xhtml"
    "OEBPS/Text/Section0095.xhtml"
    "OEBPS/Text/Section0096.xhtml"
    "OEBPS/Text/Section0097.xhtml"
    "OEBPS/Text/Section0098.xhtml"
    "OEBPS/Text/Section0099.xhtml"
    "OEBPS/Text/Section0100.xhtml"
    "OEBPS/Text/Section0101.xhtml"
    "OEBPS/Text/Section0102.xhtml"
    "OEBPS/Text/Section0103.xhtml"
    "OEBPS/Text/Section0104.xhtml"
    "OEBPS/Text/Section0105.xhtml"
    "OEBPS/Text/Section0106.xhtml"
    "OEBPS/Text/Section0107.xhtml"
    "OEBPS/Text/Section0108.xhtml"
    "OEBPS/Text/Section0109.xhtml"
    "OEBPS/Text/Section0110.xhtml"
    "OEBPS/Text/PicSpecimenOfLetters2.xhtml"
    "OEBPS/Text/PicAlfredGalpin.xhtml"
    "OEBPS/Text/Section0111.xhtml"
    "OEBPS/Text/Section0112.xhtml"
    "OEBPS/Text/Section0113.xhtml"
    "OEBPS/Text/Section0114.xhtml"
    "OEBPS/Text/Section0115.xhtml"
    "OEBPS/Text/Section0116.xhtml"
    "OEBPS/Text/Section0117.xhtml"
    "OEBPS/Text/Section0118.xhtml"
    "OEBPS/Text/Section0119.xhtml"
    "OEBPS/Text/Section0120.xhtml"
    "OEBPS/Text/Section0121.xhtml"
    "OEBPS/Text/Section0122.xhtml"
    "OEBPS/Text/Section0123.xhtml"
    "OEBPS/Text/Section0124.xhtml"
    "OEBPS/Text/Section0125.xhtml"
    "OEBPS/Text/Section0126.xhtml"
    "OEBPS/Text/Section0127.xhtml"
    "OEBPS/Text/Section0128.xhtml"
    "OEBPS/Text/Section0129.xhtml"
    "OEBPS/Text/Section0130.xhtml"
    "OEBPS/Text/Section0131.xhtml"
    "OEBPS/Text/Section0132.xhtml"
    "OEBPS/Text/Section0133.xhtml"
    "OEBPS/Text/Section0134.xhtml"
    "OEBPS/Text/Section0135.xhtml"
    "OEBPS/Text/Section0136.xhtml"
    "OEBPS/Text/Section0137.xhtml"
    "OEBPS/Text/Section0138.xhtml"
    "OEBPS/Text/Section0139.xhtml"
    "OEBPS/Text/Section0140.xhtml"
    "OEBPS/Text/Section0141.xhtml"
    "OEBPS/Text/Section0142.xhtml"
    "OEBPS/Text/Section0143.xhtml"
    "OEBPS/Text/Section0144.xhtml"
    "OEBPS/Text/Section0145.xhtml"
    "OEBPS/Text/Section0146.xhtml"
    "OEBPS/Text/Section0147.xhtml"
    "OEBPS/Text/Section0148.xhtml"
    "OEBPS/Text/Section0149.xhtml"
    "OEBPS/Text/Section0150.xhtml"
    "OEBPS/Text/Section0151.xhtml"
    "OEBPS/Text/Section0152.xhtml"
    "OEBPS/Text/Section0153.xhtml"
    "OEBPS/Text/Section0154.xhtml"
    "OEBPS/Text/Section0155.xhtml"
    "OEBPS/Text/Section0156.xhtml"
    "OEBPS/Text/Section0157.xhtml"
    "OEBPS/Text/Section0158.xhtml"
    "OEBPS/Text/Section0159.xhtml"
    "OEBPS/Text/Section0160.xhtml"
    "OEBPS/Text/PicLovecraftInBoston.xhtml"
    "OEBPS/Text/PicLovecraftSilhouette.xhtml"
    "OEBPS/Text/Section0161.xhtml"
    "OEBPS/Text/Section0162.xhtml"
    "OEBPS/Text/Section0163.xhtml"
    "OEBPS/Text/Section0164.xhtml"
    "OEBPS/Text/Section0165.xhtml"
    "OEBPS/Text/Section0166.xhtml"
    "OEBPS/Text/Section0167.xhtml"
    "OEBPS/Text/Section0168.xhtml"
    "OEBPS/Text/Section0169.xhtml"
    "OEBPS/Text/Section0170.xhtml"
    "OEBPS/Text/Section0171.xhtml"
    "OEBPS/Text/Section0172.xhtml"
    "OEBPS/Text/Section0173.xhtml"
    "OEBPS/Text/Section0174.xhtml"
    "OEBPS/Text/Section0175.xhtml"
    "OEBPS/Text/Section0176.xhtml"
    "OEBPS/Text/Section0177.xhtml"
    "OEBPS/Text/Section0178.xhtml"
    "OEBPS/Text/Colophon.xhtml"
    "OEBPS/Text/BackFlap.xhtml"
    "OEBPS/Text/BackCoverAnnotation.xhtml"
    "OEBPS/Text/BackCover.xhtml"
    "OEBPS/Text/nav.xhtml"
    "OEBPS/Images/"
    "OEBPS/Styles/"
    "OEBPS/Fonts"
)

# =============================================
# MAIN SCRIPT
# =============================================

cd "$(dirname "$0")/$SRC_FOLDER" || {
    echo "Error: cannot cd into my_book folder"
    exit 1
}

# Remove old EPUB if it exists
rm -f "$EPUB_NAME_REL"

echo "Building EPUB: $EPUB_NAME"
echo "Source folder: $SRC_FOLDER"
echo "Adding files in defined order..."

# 1. Add mimetype - MUST be first and STORED (no compression)
if [[ -f "mimetype" ]]; then
    zip -X -0 "$EPUB_NAME_REL" "mimetype"
    echo "  added: mimetype (stored, no compression)"
else
    echo "ERROR: mimetype file not found!"
    exit 1
fi

# 2. Add all other files in the specified order (with compression)
for file in "${FILE_ORDER[@]:1}"; do    # skip first element (mimetype)
    if [[ -e "$file" ]]; then
        zip -X -9 -r "$EPUB_NAME_REL" "$file" > /dev/null
        echo "  added: $file"
    else
        echo "  WARNING: file not found, skipping → $file"
    fi
done

echo ""
echo "EPUB created: $EPUB_NAME"
echo "Total files added: $(zip -sf "$EPUB_NAME_REL" | grep -c '^  [a-zA-Z0-9]')"

cd ..

./epubcheck.sh "$EPUB_NAME"

# Optional: quick validation
#if command -v epubcheck >/dev/null 2>&1; then
#    echo ""
#    echo "Running epubcheck..."
#    epubcheck "$EPUB_NAME_REL" | grep -E "Valid|ERROR|WARNING"
#else
#    echo "epubcheck not found — consider installing it for validation"
#fi

exit 0