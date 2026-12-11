[![Python Package CI](https://github.com/robco/robotframework-aivision/actions/workflows/python-package.yml/badge.svg)](https://github.com/robco/robotframework-aivision/actions/workflows/python-package.yml)

[!["Buy Me A Coffee"](https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png)](https://www.buymeacoffee.com/robco)
# Robot Framework AI Vision Library

AI VIsion Library for Robot Framework that verifies UI/screenshots (including template “look & feel”) by sending instructions plus one or more images to an OpenAI-compatible API (Ollama, OpenAI, Perplexity, Gemini, etc.).

The main keyword (`Verify That`) expects the model to return a strict `RESULT:` / `EXPLANATION:` format and will fail the test if the result is not `pass`.

## Features

- Visual assertions on one or more screenshots using natural-language instructions.
- Optional non-image attachments (txt, pdf, source, log) included as context for assertions.
- Audio and video files attached to the model as-is (no conversion), e.g. to verify speech language or what a screen recording shows. The way media is placed into the request (`media_transport`) adapts to the provider (OpenAI, Gemini / Vertex AI, custom gateways).
- Template comparison keyword to validate “actual vs expected” look & feel (optionally creates a side-by-side image).
- Image utilities built on Pillow: open/convert, watermark, combine images, auto-generate names, save into Robot Framework output directory.
- Configurable AI system prompt for enforcing response format and verification behavior.
- Works with multiple providers via the `openai` Python client and OpenAI-compatible endpoints (`base_url`).

## Keywords Documentation

Keywords documentation can be found [here](https://robco.github.io/robotframework-aivision/).

## Installation

**Install from PyPI (once published):**
```bash
pip install -U robotframework-aivision
```

Runtime dependencies include Robot Framework, Pillow, and the `openai` Python client.

## Configuration

Import the library in Robot Framework and choose a provider using `platform` plus optional overrides (`base_url`, `api_key`, `model`, `image_detail`, `image_dpi`, `system_prompt`, `media_transport`).

### Robot Framework import examples

**Default (Ollama-like local setup):**
```robotframework
*** Settings ***
Library  AIVision
```

**OpenAI (API key required):**
```robotframework
*** Settings ***
Library  AIVision
... platform=OpenAI
... api_key=%{OPENAI_API_KEY}
... model=gpt-5.2
```

**Perplexity:**
```robotframework
*** Settings ***
Library  AIVision
... platform=Perplexity
... api_key=%{PPLX_API_KEY}
... model=sonar-pro
```

**Gemini (OpenAI-compatible endpoint):**
```robotframework
*** Settings ***
Library  AIVision
... platform=Gemini
... api_key=%{GEMINI_API_KEY}
... model=gemini-2.5-flash
```

**Custom endpoint / gateway (e.g. Vertex AI OpenAI-compatible API):**
```robotframework
*** Settings ***
Library  AIVision
... platform=Manual
... base_url=https://my-gateway.example.com/v1/vertex/openai
... api_key=%{GATEWAY_TOKEN}
... model=gemini-2.5-flash
```

### Advanced configuration

You can override the default AI system prompt that enforces the strict `RESULT:` / `EXPLANATION:` response format.

```robotframework
*** Settings ***
Library  AIVision
... platform=OpenAI
... api_key=%{OPENAI_API_KEY}
... system_prompt=You are a test automation assistant. Return exactly: RESULT: pass|fail and EXPLANATION: ...
```

### Supported platforms (defaults)

The library defines these platform presets (model and `base_url`) which you can override via import arguments.

| Platform | Default `base_url` | Default model | API key | Default `media_transport` |
|---|---|---|---|---|
| Ollama | `http://localhost:11434/v1` | `kimi-k2.5:cloud` | Not required. | auto (see below) |
| DockerModel | `http://localhost:12434/engines/v1` | `ai/qwen3-vl:8B-Q8_K_XL` | Not required. | auto (see below) |
| OpenAI | `https://api.openai.com/v1` | `gpt-5.2` | Required. | `input_audio` |
| Perplexity | `https://api.perplexity.ai` | `sonar-pro` | Required. | auto (see below) |
| Gemini | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-2.5-flash` | Required. | `image_url` |
| Manual | `None` | `None` | Required. | auto (see below) |

"auto" means `image_url` when the model name contains `gemini`, otherwise `input_audio`.

## Keywords

All keywords below are implemented in `AIVision` and are available after importing the library.

| Keyword | Purpose |
|---|---|
| `Verify That` | Send one or more screenshots and/or file attachments with instructions to the model, parse the `RESULT` and raise `AssertionError` on failure. |
| `Verify Screenshot Matches Look And Feel Template` | Compare a screenshot against a reference template with built-in instructions, optional `override_instructions`, optional `additional_instructions`, and optional combined image creation. |
| `Open Image` | Open an image (and optionally convert mode, default `RGB`). |
| `Save Image` | Save a PIL image to a path (defaults to RF output directory) with optional watermark. |
| `Generate Image Name` | Create a unique timestamp-based filename with prefix/extension. |
| `Combine Images On Paths Side By Side` | Combine two image files side-by-side (optionally watermark) and optionally save. |
| `Combine Images Side By Side` | Combine two in-memory PIL images side-by-side (optionally watermark). |
| `Add Watermark To Image` | Add watermark text using the included font file. |

## Usage examples

### Simple visual assertion

```robotframework
*** Settings ***
Library  AIVision  platform=Ollama

*** Test Cases ***
Login button is correct
   Verify That  ${CURDIR}/screens/login.png  Login button is visible and labeled as 'Sign In'
```

### Visual assertion with attachments

```robotframework
*** Settings ***
Library  AIVision

*** Test Cases ***
UI matches log output
   @{files}  =  Create List  ${CURDIR}/screens/home.png  ${CURDIR}/logs/ui.log
   Verify That  ${files}  The log mentions the same banner text shown on the page.
```

Note: For PDF attachments, the library will extract text using `PyMuPDF` (fitz). If no text is found and a vision model is in use, it will try to render PDF pages as images using `PyMuPDF` (fitz); otherwise the PDF is included as base64 text. All other non-image attachments are read as text by default (including unknown extensions).

### Audio and video assertions

```robotframework
*** Settings ***
Library  AIVision  platform=Gemini  api_key=%{GEMINI_API_KEY}

*** Test Cases ***
Recording is in Slovak
   Verify That  ${CURDIR}/media/recording.m4a  Speech in this recording is in Slovak language.

Screen recording shows login
   Verify That  ${CURDIR}/media/login.mp4  The video shows the user successfully logging in.
```

Audio and video files are sent to the model as-is, base64 encoded, without any conversion or truncation.

Supported audio: `wav`, `mp3`, `m4a`, `aac`, `ogg`, `oga`, `opus`, `flac`, `aif`, `aiff`, `weba`.
Supported video: `mp4`, `m4v`, `mov`, `webm`, `mkv`, `avi`, `mpeg`, `mpg`, `wmv`, `flv`, `3gp`.

Providers expect media in different content part types, so this is configurable with the `media_transport` library import argument:

| `media_transport` | Audio sent as | Video sent as | Use with |
|---|---|---|---|
| `input_audio` | `input_audio` part (`format` from file extension, e.g. `mp3`) | `file` part with a data URI | OpenAI |
| `image_url` | `image_url` part with a data URI (e.g. `data:audio/mpeg;base64,...`) | `image_url` part with a data URI | Gemini, Vertex AI OpenAI-compatible endpoints |
| `file` | `file` part with a data URI | `file` part with a data URI | Providers/gateways that accept generic file parts |

If `media_transport` is not set, the platform default is used (see [Supported platforms](#supported-platforms-defaults)). Override it explicitly when needed:

```robotframework
*** Settings ***
Library  AIVision  platform=Manual  base_url=https://my-gateway/v1  api_key=%{TOKEN}  model=my-model
...                media_transport=image_url
```

**Important:** many OpenAI-compatible endpoints silently drop content parts they do not support instead of returning an error. The model then answers without the media and, if the instruction already states the expected answer (e.g. "speech is in Slovak"), it may simply agree. To check that media really reaches the model, ask a question it can only answer by listening/watching, e.g. "Provide a transcript and the language of the speech", or verify a claim that must fail. If the model behaves as if nothing was attached, try a different `media_transport` value.

The selected model and endpoint must support audio/video input and the given file format. Files are inlined as base64 in the request, so provider request size limits apply.

### Compare screenshot to design template

```robotframework
*** Settings ***
Library  AIVision

*** Test Cases ***
Home page matches template
   Verify Screenshot Matches Look And Feel Template
   ...  ${CURDIR}/screens/home_actual.png
   ...  ${CURDIR}/templates/home_expected.png
```

### Override template instructions

```robotframework
*** Settings ***
Library  AIVision

*** Test Cases ***
Home page matches template - custom rules
   Verify Screenshot Matches Look And Feel Template
   ...  ${CURDIR}/screens/home_actual.png
   ...  ${CURDIR}/templates/home_expected.png
   ...  override_instructions=Verify layout, spacing, typography, and brand colors match the template exactly.
```

### Add additional template instructions

```robotframework
*** Settings ***
Library  AIVision

*** Test Cases ***
Home page matches template - ignore dynamic parts
   Verify Screenshot Matches Look And Feel Template
   ...  ${CURDIR}/screens/home_actual.png
   ...  ${CURDIR}/templates/home_expected.png
   ...  additional_instructions=Ignore the live clock and rotating promotional banner.
```

`additional_instructions` is appended to the default template checks (or to `override_instructions` if you provide both).
