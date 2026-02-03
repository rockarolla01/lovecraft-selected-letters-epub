#!/usr/bin/env bash
#
# build-epub.sh
# Creates an EPUB file with controlled file order using an array
#

EPUBCHECK_FOLDER="epubcheck-5.3.0"

java -jar "$EPUBCHECK_FOLDER/epubcheck.jar" "$1"
