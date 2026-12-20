# Third-party notices

SurveyDelta installs its Python dependencies separately through the package manager. Their distributions include these notices.

| Dependency verified | License files in the installed distribution |
| --- | --- |
| [openpyxl 3.1.5](https://pypi.org/project/openpyxl/3.1.5/) | MIT. See `LICENCE.rst`. |
| [et_xmlfile 2.0.0](https://pypi.org/project/et-xmlfile/2.0.0/) | MIT. See `LICENCE.rst`. Portions derived from the Python standard library have additional terms and notices in `LICENCE.python`. |

The example questions and option labels were written for this project. The workbooks contain synthetic question definitions.

## Browser and development tooling

The browser bundle uses original SurveyDelta JavaScript, HTML and CSS, standard browser APIs and installed system fonts. It includes no external application library or bundled font. Previously released standalone ZIPs retain the license and notices shipped with them.

The browser test environment separately installs Playwright (Apache-2.0), pyee (MIT), greenlet (MIT and Python-2.0) and typing-extensions (PSF-2.0). Their wheels include their own license notices. The Playwright driver and browser binaries belong to the test environment and are not included in the release archives.
