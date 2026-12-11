# MIT License
#
# Copyright (c) 2025 Róbert Malovec
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

from AIVision.genai import GenAI
from AIVision.attachments import AttachmentProcessor
from unittest.mock import patch
from AIVision.platforms import Platforms
import pytest
import base64


def test_prepare_prompt_includes_text_attachment(tmp_path):
    attachment = tmp_path / "notes.txt"
    attachment.write_text("Hello from attachment")

    genai = GenAI(initialize=False)
    prompt = genai._prepare_prompt(
        "Check text attachment",
        image_paths=[],
        attachment_paths=[str(attachment)]
    )

    content = prompt[0]["content"]
    attachment_blocks = [item for item in content if item.get("type") == "text"]
    assert any("ATTACHMENT:" in item["text"] and "Hello from attachment" in item["text"]
               for item in attachment_blocks)


def test_prepare_prompt_includes_unknown_extension_as_text(tmp_path):
    attachment = tmp_path / "data.bin"
    attachment.write_bytes(b"abc123")

    genai = GenAI(initialize=False)
    prompt = genai._prepare_prompt(
        "Check binary attachment",
        image_paths=[],
        attachment_paths=[str(attachment)]
    )

    content = prompt[0]["content"]
    attachment_blocks = [item for item in content if item.get("type") == "text"]
    assert any("format: text" in item["text"] and "abc123" in item["text"]
               for item in attachment_blocks)


def test_format_attachment_uses_pdf_text_when_available(tmp_path, monkeypatch):
    attachment = tmp_path / "file.pdf"
    attachment.write_bytes(b"%PDF-1.4 mock")

    processor = AttachmentProcessor(supports_vision=False)
    monkeypatch.setattr(processor, "_read_pdf_text", lambda path: ("PDF TEXT", False, True))

    items = processor.prepare_attachment_content(str(attachment))
    text_items = [item for item in items if item.get("type") == "text"]
    assert any("format: pdf text" in item["text"] and "PDF TEXT" in item["text"]
               for item in text_items)


def test_format_attachment_unknown_extension_defaults_to_text(tmp_path):
    attachment = tmp_path / "data.unknown"
    attachment.write_text("Unknown extension content")

    processor = AttachmentProcessor(supports_vision=False)
    items = processor.prepare_attachment_content(str(attachment))
    text_items = [item for item in items if item.get("type") == "text"]

    assert any("format: text" in item["text"] and "Unknown extension content" in item["text"]
               for item in text_items)


def test_pdf_fallback_renders_images_when_no_text(tmp_path, monkeypatch):
    attachment = tmp_path / "file.pdf"
    attachment.write_bytes(b"%PDF-1.4 mock")

    processor = AttachmentProcessor(supports_vision=True)
    monkeypatch.setattr(processor, "_read_pdf_text", lambda path: ("", False, True))
    monkeypatch.setattr(processor, "_render_pdf_to_images", lambda path: ["page1.png", "page2.png"])

    items = processor.prepare_attachment_content(str(attachment))
    text_items = [item for item in items if item.get("type") == "text"]
    image_items = [item for item in items if item.get("type") == "image"]

    assert any("format: pdf images" in item["text"] for item in text_items)
    assert [item["image_path"] for item in image_items] == ["page1.png", "page2.png"]


def test_format_messages_uses_default_image_dpi():
    genai = GenAI(initialize=False)
    messages = [{"role": "user", "content": [{"type": "image", "image_path": "/tmp/image.png"}]}]

    with patch.object(GenAI, "_encode_image_to_base64", return_value="data:image/png;base64,abc") as mock_encode:
        genai._format_messages_for_openai(messages)

    mock_encode.assert_called_once_with("/tmp/image.png", dpi=72)


def test_format_messages_uses_custom_image_dpi():
    genai = GenAI(initialize=False, image_dpi=144)
    messages = [{"role": "user", "content": [{"type": "image", "image_path": "/tmp/image.png"}]}]

    with patch.object(GenAI, "_encode_image_to_base64", return_value="data:image/png;base64,abc") as mock_encode:
        genai._format_messages_for_openai(messages)

    mock_encode.assert_called_once_with("/tmp/image.png", dpi=144)


AUDIO_BYTES = b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00\xff\xfe\x80binary-audio"
VIDEO_BYTES = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00\xff\xfe\x80binary-video"


def test_audio_attachment_is_not_read_as_text(tmp_path):
    attachment = tmp_path / "nahravka.m4a"
    attachment.write_bytes(AUDIO_BYTES)

    processor = AttachmentProcessor(supports_vision=True)
    items = processor.prepare_attachment_content(str(attachment))

    assert items[0]["type"] == "text"
    assert "ATTACHMENT: nahravka.m4a (mime: audio/mp4" in items[0]["text"]
    assert "format: audio" in items[0]["text"]
    assert "binary-audio" not in items[0]["text"]
    assert items[1] == {"type": "audio", "audio_path": str(attachment),
                        "mime_type": "audio/mp4", "format": "m4a"}


def test_video_attachment_is_not_read_as_text(tmp_path):
    attachment = tmp_path / "clip.MP4"
    attachment.write_bytes(VIDEO_BYTES)

    processor = AttachmentProcessor(supports_vision=True)
    items = processor.prepare_attachment_content(str(attachment))

    assert "ATTACHMENT: clip.MP4 (mime: video/mp4" in items[0]["text"]
    assert "format: video" in items[0]["text"]
    assert "binary-video" not in items[0]["text"]
    assert items[1] == {"type": "video", "video_path": str(attachment), "mime_type": "video/mp4"}


def test_audio_formats_and_mime_types():
    assert AttachmentProcessor.AUDIO_TYPES[".mp3"] == ("audio/mpeg", "mp3")
    assert AttachmentProcessor.AUDIO_TYPES[".wav"] == ("audio/wav", "wav")
    assert AttachmentProcessor.AUDIO_TYPES[".oga"] == ("audio/ogg", "ogg")
    assert AttachmentProcessor._guess_mime_type(".mov") == "video/quicktime"
    assert AttachmentProcessor._guess_mime_type(".unknown") == "text/plain"


def test_format_messages_attaches_audio_as_is_without_truncation(tmp_path):
    attachment = tmp_path / "nahravka.m4a"
    large_audio = AUDIO_BYTES * 20_000  # well above the 200 kB text attachment limit
    attachment.write_bytes(large_audio)

    genai = GenAI(initialize=False)
    prompt = genai._prepare_prompt("Check audio", image_paths=[], attachment_paths=[str(attachment)])
    formatted = genai._format_messages_for_openai(prompt)

    audio_parts = [p for p in formatted[0]["content"] if p["type"] == "input_audio"]
    assert len(audio_parts) == 1
    assert audio_parts[0]["input_audio"]["format"] == "m4a"
    assert base64.b64decode(audio_parts[0]["input_audio"]["data"]) == large_audio


def test_format_messages_attaches_video_as_is_as_data_uri(tmp_path):
    attachment = tmp_path / "clip.mov"
    attachment.write_bytes(VIDEO_BYTES)

    genai = GenAI(initialize=False)
    prompt = genai._prepare_prompt("Check video", image_paths=[], attachment_paths=[str(attachment)])
    formatted = genai._format_messages_for_openai(prompt)

    file_parts = [p for p in formatted[0]["content"] if p["type"] == "file"]
    assert len(file_parts) == 1
    assert file_parts[0]["file"]["filename"] == "clip.mov"
    prefix = "data:video/quicktime;base64,"
    assert file_parts[0]["file"]["file_data"].startswith(prefix)
    assert base64.b64decode(file_parts[0]["file"]["file_data"][len(prefix):]) == VIDEO_BYTES


def _format_media(tmp_path, filename, data, **genai_kwargs):
    attachment = tmp_path / filename
    attachment.write_bytes(data)
    genai = GenAI(initialize=False, **genai_kwargs)
    prompt = genai._prepare_prompt("Check media", image_paths=[], attachment_paths=[str(attachment)])
    parts = genai._format_messages_for_openai(prompt)[0]["content"]
    return [p for p in parts if p["type"] != "text"]


@pytest.mark.parametrize("platform, model, expected", [
    (Platforms.OpenAI, None, "input_audio"),
    (Platforms.Gemini, None, "image_url"),
    (Platforms.Ollama, None, "input_audio"),
    (Platforms.DockerModel, None, "input_audio"),
    (Platforms.Perplexity, None, "input_audio"),
    (Platforms.Manual, "my-model", "input_audio"),
    (Platforms.Manual, "gemini-3.8-flash", "image_url"),
    (Platforms.Manual, "google/Gemini-2.5-Pro", "image_url"),
    (Platforms.Ollama, "gemini-3-flash-preview:cloud", "image_url"),
])
def test_media_transport_defaults(platform, model, expected):
    genai = GenAI(platform=platform, model=model, api_key="key", initialize=False)
    assert genai.ai_platform.media_transport == expected


@pytest.mark.parametrize("value, expected", [
    ("file", "file"),
    (" Image_URL ", "image_url"),
    ("INPUT_AUDIO", "input_audio"),
])
def test_media_transport_explicit_value_overrides_default(value, expected):
    genai = GenAI(platform=Platforms.Gemini, api_key="key", initialize=False, media_transport=value)
    assert genai.ai_platform.media_transport == expected


def test_media_transport_invalid_value_raises():
    with pytest.raises(ValueError, match="Unsupported media_transport 'base64'"):
        GenAI(initialize=False, media_transport="base64")


def test_image_url_transport_attaches_audio_as_data_uri(tmp_path):
    parts = _format_media(tmp_path, "nahravka.mp3", AUDIO_BYTES, media_transport="image_url")

    assert len(parts) == 1
    assert parts[0]["type"] == "image_url"
    prefix = "data:audio/mpeg;base64,"
    assert parts[0]["image_url"]["url"].startswith(prefix)
    assert base64.b64decode(parts[0]["image_url"]["url"][len(prefix):]) == AUDIO_BYTES


def test_image_url_transport_attaches_video_as_data_uri(tmp_path):
    parts = _format_media(tmp_path, "clip.mp4", VIDEO_BYTES, platform=Platforms.Gemini, api_key="key")

    assert len(parts) == 1
    assert parts[0]["type"] == "image_url"
    prefix = "data:video/mp4;base64,"
    assert parts[0]["image_url"]["url"].startswith(prefix)
    assert base64.b64decode(parts[0]["image_url"]["url"][len(prefix):]) == VIDEO_BYTES


def test_file_transport_attaches_audio_as_file_part(tmp_path):
    parts = _format_media(tmp_path, "nahravka.wav", AUDIO_BYTES, media_transport="file")

    assert len(parts) == 1
    assert parts[0]["type"] == "file"
    assert parts[0]["file"]["filename"] == "nahravka.wav"
    prefix = "data:audio/wav;base64,"
    assert parts[0]["file"]["file_data"].startswith(prefix)
    assert base64.b64decode(parts[0]["file"]["file_data"][len(prefix):]) == AUDIO_BYTES


def test_manual_gemini_model_uses_image_url_for_audio(tmp_path):
    parts = _format_media(tmp_path, "nahravka.mp3", AUDIO_BYTES, platform=Platforms.Manual,
                          model="gemini-3.8-flash", api_key="key", base_url="https://gateway/v1")

    assert [p["type"] for p in parts] == ["image_url"]
