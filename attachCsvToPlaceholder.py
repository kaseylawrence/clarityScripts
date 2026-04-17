#!/usr/bin/env python3
import sys
import io
import argparse
import requests
from requests.auth import HTTPBasicAuth
from xml.etree import ElementTree as ET


def setup_arguments():
    parser = argparse.ArgumentParser(
        description="Read CSV from stdin and attach to a Clarity LIMS file placeholder via REST."
    )
    parser.add_argument('-u', dest='username', required=True, help='Clarity LIMS username')
    parser.add_argument('-p', dest='password', required=True, help='Clarity LIMS password')
    parser.add_argument('-b', dest='base_uri', required=True,
                        help='Clarity LIMS base URI (e.g. https://lims.example.com/api/v2)')
    parser.add_argument('-a', dest='attached_to', required=True,
                        help='URI of the entity to attach the file to (artifact, step, project, etc.)')
    parser.add_argument('-f', dest='filename', required=True,
                        help='Filename to use for the uploaded file (e.g. report.csv)')
    return parser.parse_args()


def attach_csv_to_placeholder(base_uri, username, password, attached_to_uri, filename, csv_data):
    base_uri = base_uri.rstrip('/')
    auth = HTTPBasicAuth(username, password)
    xml_headers = {'Content-Type': 'application/xml'}

    # Step 1: POST to /glsstorage to reserve a storage location
    glsstorage_uri = f"{base_uri}/glsstorage"
    glsstorage_payload = (
        f'<file:file xmlns:file="http://genologics.com/ri/file">'
        f'<attached-to>{attached_to_uri}</attached-to>'
        f'<original-location>{filename}</original-location>'
        f'</file:file>'
    ).encode('utf-8')

    print(f"Creating storage location at: {glsstorage_uri}")
    storage_resp = requests.post(glsstorage_uri, data=glsstorage_payload, auth=auth, headers=xml_headers)
    storage_resp.raise_for_status()

    storage_root = ET.fromstring(storage_resp.content)
    if 'exception' in storage_root.tag:
        msg = (storage_root.findtext('.//{http://genologics.com/ri/exception}message')
               or storage_root.findtext('.//message') or 'Unknown error')
        raise RuntimeError(f"glsstorage error: {msg}")

    # Step 2: POST the storage response to /files to create the file record
    files_uri = f"{base_uri}/files"
    print(f"Creating file record at: {files_uri}")
    file_resp = requests.post(files_uri, data=storage_resp.content, auth=auth, headers=xml_headers)
    file_resp.raise_for_status()

    file_root = ET.fromstring(file_resp.content)
    if 'exception' in file_root.tag:
        msg = (file_root.findtext('.//{http://genologics.com/ri/exception}message')
               or file_root.findtext('.//message') or 'Unknown error')
        raise RuntimeError(f"files error: {msg}")

    file_uri = file_root.get('uri')
    file_limsid = file_root.get('limsid')
    if not file_uri:
        raise RuntimeError("No file URI returned from /files endpoint")

    print(f"File record created: {file_limsid}")

    # Step 3: Upload the CSV content as multipart/form-data
    upload_url = f"{file_uri}/upload"
    print(f"Uploading '{filename}' to: {upload_url}")
    upload_resp = requests.post(
        upload_url,
        files={'file': (filename, io.BytesIO(csv_data), 'text/csv')},
        auth=auth,
    )
    upload_resp.raise_for_status()

    print(f"Successfully attached '{filename}' (LIMS ID: {file_limsid})")
    return file_limsid, file_uri


def main():
    args = setup_arguments()

    print("Reading CSV data from stdin...")
    csv_data = sys.stdin.buffer.read()
    if not csv_data:
        print("ERROR: No data received on stdin", file=sys.stderr)
        sys.exit(1)

    print(f"Read {len(csv_data)} bytes")

    attach_csv_to_placeholder(
        base_uri=args.base_uri,
        username=args.username,
        password=args.password,
        attached_to_uri=args.attached_to,
        filename=args.filename,
        csv_data=csv_data,
    )


if __name__ == '__main__':
    main()
