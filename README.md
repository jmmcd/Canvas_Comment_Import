# Canvas Comment Upload

I have a large file of student assignment grades and comments which I want to upload to Canvas.

Canvas provides an upload facility for *grades*, but no upload facility for *comments*.

This script uploads them.

# Usage

## Canvas Access Token -> `.env`

You need a personal Canvas access token, which you can generate on:

* Canvas → Account → Settings → Approved Integrations → New Access Token

You have to type in a purpose, eg "My Canvas Comment Upload". You can optionally set an expiry. 

Copy-paste the token it gives you into the file `.env.example` in this directory.

Rename that file as `.env`. 

If you set an expiry, the token stops working after that date. The script will then report `FAIL [401]` on the course check and tell you the token has expired. Generate a new token as above, and replace the old value in `.env`.

**Don't share that token or that `.env` file to anyone. If you do, go to Approved Integrations and delete the token you accidentally shared.**

## Get URL for your module

Go to your Canvas module Gradebook, then click your assignment in the spreadsheet header to go to your assignment page. Copy the URL. It will look like:

`https://universityofgalway.instructure.com/courses/44488/assignments/141952`


## Get a `csv` file

It just needs two columns - student IDs and comments. You can omit headers or include them if you have them. See `example.csv`.

## Run

`python canvas_comment_upload.py "https://universityofgalway.instructure.com/courses/44525/assignments/141951" my_comments.csv`

## Check

Go and check that it worked by looking at Canvas Gradebook.





# Alternatives

There is a Firefox Tampermonkey script, CommentImporter, provided by a US university, which I have used successfully in the past. 


# Author

Claude, prompted/designed/troubleshooted/tested by James McDermott

`james.mcdermott@universityofgalway.ie`