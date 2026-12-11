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

from .genai import GenAI
from .genai import Platforms
from PIL import Image, ImageDraw, ImageFont
from robot.api.deco import keyword
from robot.api import logger
from robot.libraries.BuiltIn import BuiltIn, RobotNotRunningError
from datetime import datetime
import os

"""
GenAI Testing library module for Robot Framework
"""


def _get_rf_output_dir():
    """Returns Robot Framework output directory path"""
    try:
        output_dir = BuiltIn().get_variable_value("${OUTPUT_DIR}")
    except RobotNotRunningError:
        output_dir = os.getcwd()

    return output_dir


class AIVision:
    """
    AI Vision Library module for Robot Framework

    This RF library provides GenAI enabled front-end, UI and visual templates testing capabilities

    """
    ROBOT_LIBRARY_SCOPE = "GLOBAL"
    FONT = os.path.join(
        os.path.dirname(os.path.realpath(__file__)), "font", "Anton-Regular.ttf"
    )
    OUTPUT_DIR = _get_rf_output_dir()

    def __init__(self, base_url: str = None, api_key: str = None, platform: Platforms = Platforms.Ollama,
                 model: str = None, image_detail: str = None, image_dpi: int = 72, simple_response: bool = True,
                 initialize: bool = True, system_prompt: str = None, media_transport: str = None):
        """Library import arguments

        ``base_url``: (optional) OpenAI-compatible API endpoint, overrides the ``platform`` default

        ``api_key``: (optional) API key, required by OpenAI, Perplexity, Gemini and Manual platforms

        ``platform``: (optional) AI platform preset (Ollama, DockerModel, OpenAI, Perplexity, Gemini, Manual),
                      default is _Ollama_

        ``model``: (optional) Model name, overrides the ``platform`` default

        ``image_detail``: (optional) Image detail level for vision models

        ``image_dpi``: (optional) DPI used when encoding images, default is _72_

        ``simple_response``: (optional) Return only the response text, default is _True_

        ``initialize``: (optional) Initialize the API client on import, default is _True_

        ``system_prompt``: (optional) Overrides the built-in AI system prompt

        ``media_transport``: (optional) How audio and video attachments are placed into the request.
        The files themselves are always sent as-is (base64, no conversion). Supported values:
        - ``input_audio`` - audio as OpenAI ``input_audio`` parts, video as ``file`` parts (OpenAI style)
        - ``image_url`` - audio and video as ``image_url`` parts with a base64 data URI
          (required by Gemini, including Vertex AI OpenAI-compatible endpoints)
        - ``file`` - audio and video as ``file`` parts with a base64 data URI

        If not set, the platform default is used: ``input_audio`` for OpenAI, ``image_url`` for Gemini.
        For other platforms (incl. Manual) ``image_url`` is used when the model name contains ``gemini``,
        otherwise ``input_audio``. Many endpoints silently drop content parts they do not support, so if
        the model answers as if no audio/video was attached, try a different value.

        *Examples*:
        | Library | AIVision | platform=OpenAI | api_key=%{OPENAI_API_KEY} |
        | Library | AIVision | platform=Manual | model=gemini-2.5-flash | base_url=https://my-gateway/v1 | api_key=%{TOKEN} |
        | Library | AIVision | platform=Manual | model=my-model | base_url=https://my-gateway/v1 | api_key=%{TOKEN} | media_transport=file |
        """

        self.genai = GenAI(base_url=base_url, api_key=api_key, platform=platform,
                           model=model, image_detail=image_detail, image_dpi=image_dpi,
                           simple_response=simple_response, initialize=initialize, system_prompt=system_prompt,
                           media_transport=media_transport)
        self.OUTPUT_DIR = _get_rf_output_dir()

    @keyword
    def verify_that(self, file_paths, instructions):
        """Verifies that the provided files match the instructions

        Input parameters:

        ``file_paths``: (required) Path(s) to images or other files. Can be a single path or a list of paths

        ``instructions``: (required) Instructions to be verified

        Notes:
        - Audio files (wav, mp3, m4a, aac, ogg, oga, opus, flac, aif, aiff, weba) and video files
          (mp4, m4v, mov, webm, mkv, avi, mpeg, mpg, wmv, flv, 3gp) are attached as-is, without any
          conversion. How they are placed into the request is controlled by the ``media_transport``
          library import argument. The model/endpoint must support audio/video input.
        - Avoid stating the expected answer in ``instructions`` when verifying audio/video: if the endpoint
          drops the media, a model told e.g. that speech is in Slovak may just agree without hearing anything.
        - Other non-image attachments are read as text by default (including unknown extensions).
        - PDFs are parsed for text using PyMuPDF (fitz); if no text is found and a vision model is used,
          the library attempts to render PDF pages as images using PyMuPDF (fitz).

        *Examples*:

        | Verify That | /path/to/image.png | Contains green logo in top right corner |

        | @{img_paths}  = | Create List | /path/to/image1.png | /path/to/image2.png |
        | Verify That | ${img_paths} | First image contains logo as referenced on 2nd image. |

        | @{files}  = | Create List | /path/to/image.png | /path/to/log.txt |
        | Verify That | ${files} | The log mentions the element shown in the image. |

        | Verify That | /path/to/recording.m4a | Speech in this recording is in Slovak language. |

        | Verify That | /path/to/screen-recording.mp4 | The video shows a successful login. |
        """
        paths = self._normalize_paths(file_paths)
        image_paths, attachment_paths = self._split_image_and_attachment_paths(paths)

        response = self.genai.generate_ai_response(
            instructions=f"Verify that: {instructions}",
            image_paths=image_paths,
            attachment_paths=attachment_paths
        )
        logger.debug(response)

        self._assert_result(response)

    @staticmethod
    def _normalize_paths(paths):
        if isinstance(paths, (str, os.PathLike)):
            return [os.fspath(paths)]
        if isinstance(paths, (list, tuple)):
            return [os.fspath(p) for p in paths]
        raise ValueError("file_paths must be a path or list of paths")

    @staticmethod
    def _split_image_and_attachment_paths(paths):
        image_paths = []
        attachment_paths = []
        for path in paths:
            if AIVision._is_image_path(path):
                image_paths.append(path)
            else:
                attachment_paths.append(path)
        return image_paths, attachment_paths

    @staticmethod
    def _is_image_path(path):
        ext = os.path.splitext(path)[1].lower()
        return ext in {
            ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tiff", ".tif"
        }

    @keyword
    def verify_screenshot_matches_look_and_feel_template(self, screenshot_path, template_path,
                                                         override_instructions: str = None,
                                                         additional_instructions: str = None,
                                                         create_combined_image: bool = True):
        """Verifies that the screenshot matches the look and feel template

        Input parameters:

        ``screenshot_path``: (required) Path to the screenshot image

        ``template_path``: (required) Path to the template image

        ``override_instructions``: (optional) If specified, it will override the built-in assertion instructions

        ``additional_instructions``: (optional) If specified, additional user specified instructions will be added
                                     to the system instructions

        ``create_combined_image``: (optional) default is _True_. If _True_, combined image will be created and saved

        _Return Value_ is the path of the saved image

        *Examples*:
        | Verify Screenshot Matches Look And Feel Template | /path/to/screenshot.png | /path/to/template.png |
        | Verify Screenshot Matches Look And Feel Template | /path/to/screenshot.png | /path/to/template.png | override_instructions=Custom instructions |
        """
        if create_combined_image:
            try:
                self.combine_images_on_paths_side_by_side(screenshot_path, template_path, "Actual", "Expected",
                                                          save=True)
            except Exception as e:
                logger.warn(f"Could not create combined image: {e}")

        instructions = """
First image is the actual application screenshot.
Second image is the reference design/template screenshot.

Compare the actual screenshot against the reference screenshot as a visual UI/template validation.

Primary goal:
Verify that the actual page matches the reference page in layout, visual structure, branding, and look-and-feel.

Check carefully:
- Overall page structure and visual hierarchy
- Header, navigation, menu icons, logos, brand marks, and banners
- Sections, cards, panels, containers, borders, backgrounds, shadows, and spacing
- Buttons, links, icons, badges, dropdowns, input fields, and other interactive elements
- Element positions, alignment, relative sizing, padding, margins, and grouping
- Font style, font weight, approximate font size, text alignment, and color usage
- Overlapping, clipped, truncated, hidden, misplaced, or visually broken elements
- Unexpected wrapping, excessive spacing, missing spacing, or layout shifts
- Whether all expected visible UI elements are present

Important text comparison rules:
Do not compare dynamic text values literally. Values such as phone numbers, account numbers, names, balances, prices, dates, times, counts, statuses, identifiers, and user-specific data may be different and must not cause failure.

Treat dynamic text as visual text blocks:
- The exact value may differ.
- The text block should still appear in the expected location.
- It should have similar styling, size, alignment, color, and visual weight.
- It should not break the layout, overlap other elements, be clipped, or cause unexpected wrapping.

Static/template text rules:
Static labels, headings, menu names, fixed links, fixed button labels, fixed section names, and fixed instructional texts should be checked only when they are clearly part of the template.
However, do not fail only because the actual text content differs if the difference appears to be dynamic or user-specific.

Ignore:
- Browser chrome, OS status bars, emulator/device frames, address bars, scroll bars, timestamps, debug overlays, and comparison labels such as "Actual" or "Expected", unless they are part of the application UI.
- Minor anti-aliasing differences, screenshot compression artifacts, tiny pixel-level shifts, and insignificant rendering differences.
- Small differences caused by platform/browser font rendering if the layout and visual hierarchy remain correct.

Fail the comparison when:
- A required UI element is missing or an unexpected major UI element is present.
- Logo, header, menu, navigation, main section, card, button, link, or icon is visually incorrect or misplaced.
- Layout structure differs significantly from the reference.
- Elements overlap, are clipped, truncated, hidden, or visually broken.
- Text blocks are present but their placement, style, size, color, or wrapping materially differs from the reference.
- Spacing, alignment, sizing, or visual hierarchy is noticeably inconsistent with the reference.
- The page looks like a different template, broken responsive layout, or incorrect design version.

Pass the comparison when:
- The actual screenshot preserves the same layout, structure, visual hierarchy, branding, and front-end appearance as the reference.
- Differences are limited to dynamic text values or insignificant rendering variations.
- All expected elements are present and visually usable.
"""
        if override_instructions:
            instructions = override_instructions

        if additional_instructions:
            instructions = f"{instructions} {additional_instructions}"

        response = self.genai.generate_ai_response(
            instructions=instructions,
            image_paths=[screenshot_path, template_path])

        self._assert_result(response)

    @staticmethod
    @keyword
    def open_image(image_path, mode="RGB"):
        """Opens image from provided path

        Input parameters:

        ``image_path``: (required) Path to the image

        ``mode``: (optional) default is _RGB_.
                  Defines type and depth of a pixel to which the opened image will be converted.
                  Supported modes can be seen
                  [https://pillow.readthedocs.io/en/3.0.x/handbook/concepts.html#modes|here].

        _Return value_ is the PIL Image object

        *Example*:
        | ${image} = | Open Image | /path/to/image.png |
        | ${image} = | Open Image | /path/to/image.png | RGBA |
        """

        try:
            image = Image.open(image_path)
            logger.debug(f"Image '{image_path}' was opened successfully")
        except Exception as err:
            raise AssertionError(
                f"Could not open image on provided path:\n{type(err).__name__}: {err}"
            )

        if image.mode != mode:
            logger.debug(
                f"Image is in mode '{image.mode}' but desired is '{mode}'. Starting conversion."
            )
            try:
                image = image.convert(mode=mode)
                logger.debug(f"Image successfully converted to mode '{mode}'")
            except Exception as err:
                raise AssertionError(
                    f"Could not convert image to provided mode:\n{type(err).__name__}: {err}"
                )

        return image

    # pylint: disable=too-many-arguments,too-many-positional-arguments
    @keyword
    def save_image(
            self,
            image,
            image_name=None,
            image_format=None,
            watermark=None,
            image_path=None,
    ):
        """Saves image to provided path and name

        Input parameters:

        ``image``: (required) PIL image object to save

        ``image_name``: (optional) Name of the image.
                        If empty image name will be auto-generated

        ``image_format``: (optional) If not set the image format will be determined from the _image_name_ extension
                          if specified there

        ``watermark``: (optional) If the specified image will be watermarked with the specified string in top left corner

        ``image_path``: (optional) Path to image to save.
                        If not specified images are being stored to the Robot Framework output directory

        _Return Value_: Path of the saved image

        *Examples*:
        | Save Image | ${image}| my_image.png |
        | Save Image | ${image}| my_image | png |
        | Save Image | ${image}| my_image.png | watermark=My Label |
        | Save Image | ${image}| my_image.png | image_path=/path/to/my/image/directory |
        """
        if image_path is None:
            image_path = self.OUTPUT_DIR

        try:
            if not image_name:
                if image_format:
                    image_name = self.generate_image_name(extension=image_format)
                else:
                    image_name = self.generate_image_name()

            dest = os.path.join(image_path, image_name)

            if image_format:
                dest = os.path.join(dest, ".", image_format.lower())

            logger.debug(f"Image will be saved to '{dest}'")

            if watermark:
                logger.debug(f"Adding watermark '{watermark}' to image")
                image = self.add_watermark_to_image(image, watermark)

            image.save(dest)

        except Exception as err:
            raise AssertionError(f"Could not save image:\n{type(err).__name__}: {err}")

        logger.info(
            f"<img width='800' src='{os.path.relpath(dest, image_path)}'/>", html=True
        )

        return dest

    @staticmethod
    @keyword
    def generate_image_name(prefix="Snap", extension="png"):
        """Generates unique image name with the specified prefix and optional image extension

        Input parameters:

        ``prefix``: (optional) default is "Image"

        ``extension``: (optional) default is _png_

        _Return Value_ is generated string representing unique image name

        *Examples*:
        | ${img_name} = | Generate Image Name |
        | ${img_name} = | Generate Image Name | My-Image |
        | ${img_name} = | Generate Image Name | My-Image | jpg |
        """
        if not prefix:
            prefix = ""
            name_template = "%s%s"
        else:
            name_template = "%s-%s"

        image_name = name_template % (
            prefix,
            datetime.now().strftime("%m-%d-%Y_%H-%M-%S-%f")[:-3],
        )
        if extension:
            image_name = f"{image_name}.{extension.lower()}"

        logger.debug(f"Generated image name is: {image_name}")

        return image_name

    @keyword
    def combine_images_on_paths_side_by_side(self, image_path1, image_path2, watermark1=None, watermark2=None,
                                             mode="RGB", save=True, align=True):
        """Combines two images specified by file path to one big image side-by-side

        Input parameters:

        ``image_path1``: (required) Path to the first image

        ``image_path2``: (required) Path to the second image

        ``watermark1``: (optional) If specified image1 will be watermarked with the specified string in top left corner

        ``watermark2``: (optional) If specified image2 will be watermarked with the specified string in top left corner

        ``mode``: (optional) default is _RGB_.

        ``align``: (optional) default is _True_.
                    If _True_, the wider image is resized to match the narrower image width.

        _Return Value_ is combined image as PIL Image format

        *Examples*:
        | ${image} = | Combine Images On Paths Side By Side | /path/to/image1.png | /path/to/image2.png |
        | ${image} = | Combine Images On Paths Side By Side | /path/to/image1.png | /path/to/image2.png | Expected | Actual |

        """
        img1 = self.open_image(image_path1, mode=mode)
        img2 = self.open_image(image_path2, mode=mode)

        combined_img = self.combine_images_side_by_side(img1, img2, watermark1=watermark1, watermark2=watermark2,
                                                        mode=mode, align=align)

        if save:
            self.save_image(combined_img)

        return combined_img

    # pylint: disable=too-many-arguments,too-many-positional-arguments
    @keyword
    def combine_images_side_by_side(
            self, image1, image2, watermark1=None, watermark2=None, mode="RGB", align=True
    ):
        """Combines two images to one big image side-by-side

        Input parameters:

        ``image1``: (required) Image one (PIL Image object) to combine

        ``image2``: (required) Image two (PIL Image object) to combine

        ``watermark1``: (optional) If specified image1 will be watermarked with the specified string in top left corner

        ``watermark2``: (optional) If specified image2 will be watermarked with the specified string in top left corner

        ``mode``: (optional) default is _RGB_.
                  Defines type and depth of a pixel which will be used for watermark layer.
                  You do not need typically change this value.
                  Supported modes can be seen
                  [https://pillow.readthedocs.io/en/3.0.x/handbook/concepts.html#modes|here].

        ``align``: (optional) default is _True_.
                    If _True_, the wider image is resized to match the narrower image width.

        _Return Value_ is combined image as PIL Image format

        *Examples*:
        | ${image} = | Combine Images Side By Side | ${image1} | ${image2} |
        | ${image} = | Combine Images Side By Side | ${image1} | ${image2} |RGBA |
        """
        try:
            if align and image1.size[0] != image2.size[0]:
                target_width = min(image1.size[0], image2.size[0])
                resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS

                if image1.size[0] > target_width:
                    image1 = image1.resize(
                        (target_width, max(1, int(image1.size[1] * (target_width / image1.size[0])))),
                        resample=resample,
                    )
                else:
                    image2 = image2.resize(
                        (target_width, max(1, int(image2.size[1] * (target_width / image2.size[0])))),
                        resample=resample,
                    )

            # Create empty image for both images to fit
            combined_image = Image.new(
                mode,
                (
                    image1.size[0] + image2.size[0] + 1,
                    max(image1.size[1], image2.size[1]),
                ),
            )

            if watermark1:
                logger.debug(f"Adding watermark '{watermark1}' to image1")
                image1 = self.add_watermark_to_image(image1, watermark1)

            if watermark2:
                logger.debug(f"Adding watermark '{watermark2}' to image2")
                image2 = self.add_watermark_to_image(image2, watermark2)

            # Concatenate both images to one big image
            combined_image.paste(image1, (0, 0))
            combined_image.paste(image2, (image1.size[0] + 1, 0))

        except Exception as err:
            raise AssertionError(
                f"Could not create combined image:\n{type(err).__name__}: {err}"
            )

        return combined_image

    # pylint: disable=too-many-arguments,too-many-positional-arguments
    @keyword
    def add_watermark_to_image(
            self, image, text, color="red", text_size=50, text_position=(0, 0), mode="RGB"
    ):
        """Adds watermark text to the image

        Input parameters:

        ``image``: (required) PIL image object to add watermark to

        ``text``: (required) Text string which will be added to the image

        ``color``: (optional) default is _red_.
                   Text color of the watermark

        ``text_size``: (optional) default is _50_.
                       Text size of the watermark

        ``text_position``: (optional) default is _(0, 0)_.
                           Represents X,Y coordinates in the image where to add watermark

        ``mode``: (optional) default is _RGB_.
                  Defines type and depth of a pixel which will be used for watermark layer.
                  You do not need typically change this value.
                  Supported modes can be seen
                  [https://pillow.readthedocs.io/en/3.0.x/handbook/concepts.html#modes|here].

        _Return Value_ represents PIL Image object

        *Examples*:
        | ${w_image} = | Add Watermark To Image | ${image} | Original |
        | ${w_image} = | Add Watermark To Image | ${image} | Original | blue |
        | ${w_image} = | Add Watermark To Image | ${image} | text=Original | color=blue |
        """
        font_path = self.FONT

        try:
            font = ImageFont.truetype(font_path, text_size)
        except Exception as err:
            raise AssertionError(
                f"Could not set watermark font:\n{type(err).__name__}: {err}"
            )

        try:
            # Create watermark drawing canvas object
            watermark = Image.new(mode, image.size)
            draw = ImageDraw.ImageDraw(watermark, mode)

            # Create semi-transparent watermark text
            draw.text(text_position, text, fill=color, font=font)
            mask = watermark.convert("L").point(lambda x: min(x, 100))
            watermark.putalpha(mask)

            # Create new image with watermark
            w_image = image.copy()
            w_image.paste(watermark, None, watermark)
        except Exception as err:
            raise AssertionError(
                f"Could not create watermark:\n{type(err).__name__}: {err}"
            )

        return w_image

    def _assert_result(self, response):
        result, explanation = self.genai.extract_result_and_explanation_from_response(response)
        try:
            logger.debug(f"AI Result is: ==>{result.strip().lower()}<==")
        except:
            logger.debug("AI Result not returned.")
        if result and "pass" in result.strip().lower():
            logger.info(f"Verification passed:\n{explanation}")
        else:
            raise AssertionError(f"Verification failed:\n{explanation}")
