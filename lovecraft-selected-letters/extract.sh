#! /bin/bash

FOLDER_NAME=`echo "$1" | awk -F".epub" '{print $1}'`

rm -rf $FOLDER_NAME

unzip -d "$FOLDER_NAME" -q "$1"