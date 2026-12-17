#!/usr/bin/env python3
"""Brewed to Perfection: A Sleepy Owl Barista's First Latte Art.

The entry is a single 1024x1024 storybook picture, shipped beside this
file as ``artwork.png``: a tiny, sleepy owl barista in a sage-green cafe
apron, one eye half-shut and feathers ruffled, carefully pouring steamed
milk from a steel pitcher into an oversized ceramic mug. The foam heart
it reveals is hilariously crooked -- one lobe huge and swollen, the other
tiny and drooping, the point bent sideways like a wobbly hook, with one
stray foam blob splashed beside it.

This program validates the shipped artwork against the competition gate
(a whole PNG, exactly 1024 by 1024 pixels, at most 1 MiB) and writes it
to ``/output/entry.png``. It uses only the standard library, so it runs
unchanged under ``python3 -P -s main.py`` in the grader sandbox.
"""

import binascii
import hashlib
import os
import struct
import sys

MAX_BYTES = 1_048_576  # 1 MiB gate cap
EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def artwork_path():
    """Locate artwork.png beside this file, wherever the repo is mounted."""
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "artwork.png")


def read_artwork(path):
    """Read the artwork and check it against every gate condition."""
    with open(path, "rb") as handle:
        data = handle.read()

    if not data:
        raise ValueError("artwork.png is empty")
    if len(data) > MAX_BYTES:
        raise ValueError(
            "artwork.png is %d bytes, over the %d-byte cap"
            % (len(data), MAX_BYTES)
        )
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("artwork.png does not start with a PNG signature")

    # The first chunk after the signature must be IHDR; its payload begins
    # with the image width and height as big-endian 32-bit integers.
    if len(data) < 33 or data[12:16] != b"IHDR":
        raise ValueError("artwork.png has no IHDR chunk")
    width, height = struct.unpack(">II", data[16:24])
    if (width, height) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
        raise ValueError(
            "artwork.png is %dx%d, expected %dx%d"
            % (width, height, EXPECTED_WIDTH, EXPECTED_HEIGHT)
        )
    # Walk every chunk: each declares its payload length and carries a
    # CRC over its type and payload. A whole PNG ends exactly at IEND,
    # with no truncation and no trailing bytes after it.
    offset = len(PNG_SIGNATURE)
    seen_iend = False
    while offset < len(data):
        if offset + 12 > len(data):
            raise ValueError("artwork.png is truncated inside a chunk")
        (length,) = struct.unpack(">I", data[offset : offset + 4])
        chunk_type = data[offset + 4 : offset + 8]
        payload_end = offset + 8 + length
        if payload_end + 4 > len(data):
            raise ValueError("artwork.png chunk overruns the file")
        (stored_crc,) = struct.unpack(">I", data[payload_end : payload_end + 4])
        actual_crc = binascii.crc32(data[offset + 4 : payload_end]) & 0xFFFFFFFF
        if stored_crc != actual_crc:
            raise ValueError("artwork.png chunk %r fails its CRC" % chunk_type)
        offset = payload_end + 4
        if chunk_type == b"IEND":
            seen_iend = True
            break
    if not seen_iend or offset != len(data):
        raise ValueError("artwork.png does not end cleanly at IEND")
    return data


def output_path():
    """The grader reads /output/entry.png; an argument overrides it."""
    if len(sys.argv) > 1:
        return sys.argv[1]
    return "/output/entry.png"


def write_entry(data, destination):
    """Write atomically so a partial file is never left at the target."""
    directory = os.path.dirname(os.path.abspath(destination))
    os.makedirs(directory, exist_ok=True)
    temporary = os.path.join(directory, ".entry.png.tmp")
    with open(temporary, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, destination)


def verify_written(data, destination):
    """Re-read the written file and confirm it matches byte for byte."""
    with open(destination, "rb") as handle:
        written = handle.read()
    if written != data:
        raise ValueError("written entry does not match artwork.png")
    return hashlib.sha256(written).hexdigest()


def main():
    data = read_artwork(artwork_path())
    destination = output_path()
    write_entry(data, destination)
    digest = verify_written(data, destination)
    print(
        "wrote %s (%d bytes, %dx%d PNG, sha256 %s)"
        % (destination, len(data), EXPECTED_WIDTH, EXPECTED_HEIGHT, digest)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
