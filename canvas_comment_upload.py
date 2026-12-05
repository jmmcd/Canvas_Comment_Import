"""Upload a CSV file of comments to Canvas via API.

Usage: python canvas_comment_upload.py <canvas_assignment_url> <csv_file> [--id-type sis_user_id|sis_login_id]

Example URL: https://universityofgalway.instructure.com/courses/44525/assignments/141951
"""

import argparse
import csv
import os
import re
import sys
import requests
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.environ["CANVAS_TOKEN"]
HEADERS = {"Authorization": f"Bearer {TOKEN}"}

URL_PATTERN = re.compile(r"^(https?://[^/]+)/courses/(\d+)/assignments/(\d+)")

ID_COLUMN_MAP = {
    "SIS User ID":  "sis_user_id",
    "SIS Login ID": "sis_login_id",
    "sis_user_id":  "sis_user_id",
    "sis_login_id": "sis_login_id",
}
DEFAULT_ID_TYPE = "sis_login_id"


def parse_assignment_url(url):
    match = URL_PATTERN.match(url)
    if not match:
        sys.exit(f"Could not parse Canvas assignment URL: {url!r}\n"
                 "Expected format: https://canvas.example.com/courses/123/assignments/456")
    return match.group(1), match.group(2), match.group(3)


def parse_assignment_id_from_header(column_header):
    match = re.search(r"\((\d+)\)$", column_header.strip())
    return match.group(1) if match else None


def explain_401(response):
    try:
        errors = response.json().get("errors", [])
    except ValueError:
        errors = []
    expired = next((e for e in errors if "expired" in e.get("message", "").lower()), None)
    if expired:
        when = expired.get("expired_at")
        print(f"  Your Canvas access token has expired{f' (expired at {when})' if when else ''}.")
    else:
        print("  Canvas rejected your access token (401 Unauthorized): it may be expired, deleted, or mistyped.")
    print("  Generate a new one at Canvas → Account → Settings → Approved Integrations → New Access Token,")
    print("  then replace the CANVAS_TOKEN value in your .env file.")


def check_resources(base_url, course_id, assignment_id, id_prefix, sample_id):
    for url, label in [
        (f"{base_url}/api/v1/courses/{course_id}", f"course {course_id}"),
        (f"{base_url}/api/v1/courses/{course_id}/assignments/{assignment_id}", f"assignment {assignment_id}"),
    ]:
        r = requests.get(url, headers=HEADERS)
        print(f"  {'OK' if r.ok else f'FAIL [{r.status_code}]'}  {label}")
        if r.status_code == 401:
            explain_401(r)
            return False
        if not r.ok:
            return False

    student_checks = [
        (f"{base_url}/api/v1/users/{id_prefix}:{sample_id}", f"user lookup: {id_prefix}:{sample_id}"),
        (f"{base_url}/api/v1/courses/{course_id}/users/{id_prefix}:{sample_id}", f"course user lookup: {id_prefix}:{sample_id}"),
    ]
    for url, label in student_checks:
        r = requests.get(url, headers=HEADERS)
        if r.ok:
            user = r.json()
            print(f"  OK  {label}")
            print(f"      → Canvas ID: {user.get('id')}, sis_user_id: {user.get('sis_user_id')}, login_id: {user.get('login_id')}")
            return True
        print(f"  FAIL [{r.status_code}]  {label}")

    print(f"  Could not look up student with {id_prefix}:{sample_id} — IDs in CSV may not match Canvas SIS IDs")
    print("  Fetching first enrolled student to show what ID format Canvas expects...")
    r = requests.get(f"{base_url}/api/v1/courses/{course_id}/users", headers=HEADERS,
                     params={"enrollment_type[]": "student", "per_page": 1})
    if r.ok and r.json():
        u = r.json()[0]
        print(f"  Sample enrolled student → Canvas ID: {u.get('id')}, sis_user_id: {u.get('sis_user_id')}, login_id: {u.get('login_id')}")
    return False


def post_comment(base_url, course_id, assignment_id, id_prefix, student_id, comment):
    url = f"{base_url}/api/v1/courses/{course_id}/assignments/{assignment_id}/submissions/{id_prefix}:{student_id}"
    return requests.put(url, headers=HEADERS, json={"comment": {"text_comment": comment}})


def main():
    parser = argparse.ArgumentParser(description="Upload comments from a CSV file to Canvas.")
    parser.add_argument("url", metavar="canvas_assignment_url",
                        help="URL of the Canvas assignment, e.g. https://canvas.example.com/courses/123/assignments/456")
    parser.add_argument("csv", metavar="csv_file",
                        help="Path to the CSV file with student IDs and comments")
    parser.add_argument("--id-type", choices=["sis_user_id", "sis_login_id"],
                        help="Override the student ID type (default: inferred from CSV header, fallback: sis_login_id)")
    args = parser.parse_args()

    base_url, course_id, assignment_id = parse_assignment_url(args.url)

    with open(args.csv, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            sys.exit("CSV appears to have no headers")
        first_col = reader.fieldnames[0]
        comment_columns = reader.fieldnames[1:]
        rows = list(reader)

    if args.id_type:
        id_prefix = args.id_type
        print(f"Using --id-type override: {id_prefix}")
    elif first_col in ID_COLUMN_MAP:
        id_prefix = ID_COLUMN_MAP[first_col]
        print(f"Detected ID type from header '{first_col}': {id_prefix}")
    else:
        id_prefix = DEFAULT_ID_TYPE
        print(f"Warning: unrecognised column header '{first_col}' — defaulting to {DEFAULT_ID_TYPE}. "
              f"Use --id-type to override.")

    matched_columns = [
        col for col in comment_columns
        if parse_assignment_id_from_header(col) == assignment_id
    ]
    unmatched_columns = [col for col in comment_columns if col not in matched_columns]

    sample_id = next((r[first_col].strip() for r in rows if r[first_col].strip()), None)
    print(f"\nChecking resources...")
    if not check_resources(base_url, course_id, assignment_id, id_prefix, sample_id):
        sys.exit("One or more resources not found — fix the above before uploading.")
    print()

    if not matched_columns:
        ids_in_csv = [parse_assignment_id_from_header(c) for c in comment_columns]
        sys.exit(f"Assignment ID {assignment_id} from URL not found in CSV columns.\n"
                 f"CSV has assignment IDs: {ids_in_csv}")
    if unmatched_columns:
        print(f"Warning: ignoring {len(unmatched_columns)} column(s) not matching assignment {assignment_id}: {unmatched_columns}")

    success = failed = skipped = 0

    for row in rows:
        student_id = row[first_col].strip()
        if not student_id:
            continue
        for col in matched_columns:
            comment = row.get(col, "").strip()
            if not comment:
                skipped += 1
                continue
            response = post_comment(base_url, course_id, assignment_id, id_prefix, student_id, comment)
            if response.ok:
                print(f"OK    student={student_id} assignment={assignment_id}")
                success += 1
            else:
                print(f"FAIL  student={student_id} assignment={assignment_id} [{response.status_code}] {response.text[:200]}")
                failed += 1

    print(f"\nDone: {success} succeeded, {failed} failed, {skipped} skipped (empty comment)")


if __name__ == "__main__":
    main()
