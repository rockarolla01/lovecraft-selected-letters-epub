#!/usr/bin/env bash

# Usage:
#   ./merge_files.sh file_list.txt output.txt
#
# file_list.txt should contain one file path per line.

set -euo pipefail

OUTPUT_FILE="merged_output.txt"
LIST_FILE="epub_files.txt"
SRC_FOLDER="lovecraft_selected_letters_1"

EXCLUDE_STRINGS=(
    "/Images"
    "/Fonts"
)


should_skip_file() {
    local file="$1"

    for pattern in "${EXCLUDE_STRINGS[@]}"; do
        if [[ "$file" == *"$pattern"* ]]; then
            echo "Skipping $file (matched: $pattern)" >&2
            return 0
        fi
    done

    return 1
}


# Clear/create output file
> "$OUTPUT_FILE"

while IFS= read -r FILE || [[ -n "$FILE" ]]; do
    FILE="${SRC_FOLDER}/${FILE%$'\r'}"

    # Skip empty lines
    [[ -z "$FILE" ]] && continue
    
    if should_skip_file "$FILE"; then
        continue
    fi
    
    if [[ -f "$FILE" ]]; then
        cat "$FILE" >> "$OUTPUT_FILE"
        echo "" >> "$OUTPUT_FILE"   # add line break between files
    else
        echo "Warning: File not found: $FILE" >&2
    fi
done < "$LIST_FILE"

echo "Merged files into $OUTPUT_FILE"