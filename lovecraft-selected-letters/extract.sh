#! /bin/bash

EPUB_FILE=${1:-"lovecraft_selected_letters_1.epub"}

FOLDER_NAME=`echo "${EPUB_FILE}" | awk -F".epub" '{print $1}'`

rm -rf $FOLDER_NAME

unzip -d "$FOLDER_NAME" -q "${EPUB_FILE}"