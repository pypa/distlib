Change log for ``distlib``
--------------------------

0.4.6 (future)
~~~~~~~~~~~~~~

Released: Not yet.

- database

    - Read ``requires.txt`` of a zipped ``.egg`` that has no ``top_level.txt``,
      instead of dropping the requirements, and ``top_level.txt`` of one that
      has no ``requires.txt``. Thanks to Chandan Kumar for the patch.

    - Stop following cycles when displaying a dependency graph. Thanks to
      Andy Zhang for the patch.

- locators

    - Skip the ``urls`` and ``digests`` entries of a project's result when
      ``AggregatingLocator`` checks the versions found by one of its locators
      against the requirement, so that ``locate()`` returns the matching
      distribution instead of raising ``UnsupportedVersionError: Not a valid
      version: urls``, and so that a locator with no matching version no longer
      stops the search in the locators after it. Thanks to QianEric for the patch.

    - Cap the size of an index response read by
      ``SimpleScrapingLocator.get_page()`` at ``decode_size_limit``, so that a
      plain (unencoded) response from a malicious or compromised index cannot
      exhaust memory before the decompression cap runs. Thanks to justwild
      for the patch.

    - Do not queue non-public hosts in SimpleScrapingLocator. Thanks to Antoni
      Arliando for the patch.

    - Harden regexes which were causing quadratic time processing on malformed pages.
      Thanks to F1 Security Team HLML for the patch.

- manifest

    - Explore the directory tree again in the next directive processed after
      ``Manifest.clear()``, so that it finds the files instead of reporting that
      none of them match. Thanks to QianEric for the patch.

    - Match complete filenames in global and recursive manifest directives.
      Thanks to Salaheddine Naslouby for the patch.

- markers

    - Compare the names in ``extra`` markers in their normalized form, as PEP 685
      requires, so that ``extra == "foo_bar"`` matches the extra ``Foo-Bar``.
      Thanks to Romil Patel for the patch.

- metadata

    - Read and write every ``Dynamic`` header of legacy metadata, as a list, as
      PEP 643 allows it to be repeated, instead of keeping only the first one.
      Thanks to Chandan Kumar for the patch.

    - Keep the whole URL of a ``Project-URL`` header of legacy metadata when it
      contains a comma, instead of dropping what follows the comma.
      Thanks to Chandan Kumar for the patch.

- util

    - Report the elapsed time for a completed progress bar whose range is
      empty, instead of ``??:??:??``, since ``format_duration()`` treated
      ``cur == min`` as unknown even when the progress was done. Thanks to
      QianEric for the patch.

    - Remove a dangling symbolic link before writing to its path with
      ``FileOperator.write_binary_file()``, instead of following it and
      writing the data to the link's target. Thanks to QianEric for the patch.

    - Read the credentials of the ``index-servers`` entry whose repository
      matches the index URL in ``PyPIRCFile.read()``, instead of those of the
      last entry in the list. Thanks to QianEric for the patch.

    - Check archive symlinks again when a later link changes their target in
      ``unarchive()``. Thanks to Marco Heite for the patch.

    - Check the certificate against the tunnel host when HTTPSConnection goes
      through a proxy. Thanks to Marco Heite for the patch.

    - Read a tarball passed to ``unarchive()`` with an explicit ``format``,
      instead of raising ``UnboundLocalError``, as the ``tarfile`` mode was
      only picked when the format came from the filename. Thanks to QianEric
      for the patch.

    - Allow event subscribers to unsubscribe during publication. Thanks to
      Abhi for the patch.

    - Handle progress correctly when the range is empty. Thanks to Abhi for the
      patch.

    - Update elapsed time when stopping progress with an unknown maximum.
      Thanks to shdra06 for the patch.

    - Ensure that ~/.pypirc, if created, has 0o600 permissions. Thanks to
      F1 Security Team HLML for the patch.

      Users are advised to run ``chmod 0600 ~/.pypirc`` ro ensure the
      permissions are correct for ~/.pypirc.

    - Raise SyntaxError for deeply nested marker parentheses. Thanks to
      mti4V2 for the patch.

    - Keep shared prerequisites in order in Sequencer.get_steps. Thanks to
      guobingke for the patch.

    - Report malformed URLs as requirement syntax errors. Thanks to
      plalwani5 for the patch.

    - Allow hyphens in every flag of an export specification. Thanks to
      pranjalthebhatia for the patch.

    - Have the ``ssl`` module check the host name as part of the handshake in
      ``HTTPSConnection``, rather than matching the certificate afterwards with
      ``match_hostname()``, which the standard library no longer has from
      Python 3.12. On current Python versions, this means that an IP address
      is matched against the IP addresses in the certificate and not against
      its DNS names, and that a wildcard has to stand for a whole label. Thanks
      to Manoj Kumar for the patch.

- wheel

    - Check only the directory segments of a ``Wheel.update()`` entry for
      ``..``, so that an entry such as ``__main__..py`` is accepted there as
      it already is in ``Wheel.verify()``. Thanks to QianEric for the patch.

    - Fix ``Wheel.update()`` version bumping for PEP 440 local and hyphenated
      versions. Thanks to Kaushik for the patch.

- docs

    - Use the real parameter names in the API reference, for ``ScriptMaker``,
      ``enquote_executable()``, ``DirectoryLocator``, ``DependencyFinder.find()``,
      ``PackageIndex.search()``, ``PackageIndex.upload_file()`` and ``Wheel``, and
      remove parameters that no longer exist from ``read_exports()``,
      ``write_exports()`` and ``PackageIndex``. Thanks to Thejesh for the patch.


0.4.5
~~~~~

Released: 2026-12-10

- compat

    - Add ``text_open()``, used instead of ``codecs.open()``, which is deprecated
      in Python 3.14. Thanks to mao (maoxor) for the patch.

- database

    - Read ``top_level.txt`` from ``.egg-info`` directories, so that
      ``EggInfoDistribution.modules`` is populated for that layout, as it
      already is for the ``.egg`` and ``.dist-info`` layouts.
      Thanks to Chandan Kumar for the patch.

    - Report each dependent distribution once in ``get_dependent_dists()``, so
      that a distribution reached along more than one path is no longer listed
      twice. Thanks to QianEric for the patch.

    - Prefix the digest returned by ``get_hash()`` with the hasher that produced
      it, so that ``check_installed_files()`` no longer reports every file as
      modified when a ``RECORD`` entry names a hash other than the default.
      Thanks to QianEric for the patch.

- manifest

    - Preserve regular-file symlinks in manifest discovery. Thanks to
      Aryan Ganjoo for the patch.

    - Raise ``DistlibException`` on empty manifest directives. Thanks to
      Jeffrey D. Cooney for the patch.

- markers

    - Raise ``SyntaxError`` for a marker that is a variable or a string alone, such as
      ``python_version`` in ``foo ; python_version``. It was accepted, and
      ``interpret()`` returned the value of the variable, so the requirement always applied.
      Thanks to Chandan Kumar for the patch.

    - Accept a wildcard in ``==`` and ``!=`` comparisons of ``python_version``,
      ``python_full_version`` and ``implementation_version`` markers, as in
      ``python_version == "3.13.*"``.
      Thanks to Chandan Kumar for the patch.

    - Compare implementation_version markers numerically. Thanks to Jeffrey D. Cooney
      for the patch.

- metadata

    - Convert the ``Keywords`` header of legacy metadata to ``keywords`` when
      the metadata is exposed as the JSON mapping, so that
      ``Metadata.dictionary`` and ``Metadata.write()`` no longer drop it.
      Thanks to QianEric for the patch.

    - Read an empty ``Keywords`` or ``Platform`` value of legacy metadata as an
      empty list, not as a list holding one empty string. Thanks to Chandan Kumar for
      the patch.

- resources

    - Fix resource lookup for explicit empty ZIP directories. Thanks to
      Hulk (hulkbig) for the patch.

    - Skip resource children that no longer exist during iteration.
      Thanks to Jeffrey D. Cooney for the patch.

- util

    - Raise ``SyntaxError`` rather than ``IndexError`` for environment markers
      missing a closing parenthesis. Thanks to Yuki Morikawa for the patch.

    - Preserve current bytecode caches and honor the requested optimization
      level when compiling source files. Thanks to Jeffrey D. Cooney for the patch.

    - Remove dangling symbolic links when ensuring that a path is removed.
      Thanks to Jeffrey D. Cooney for the patch.

    - Keep the epoch separator in requirement version tokens. Thanks to
      Lim Jooyoung for the patch.

    - Accept a ``file:///`` URL, which has an empty netloc, in a requirement.
      Thanks to Chandan Kumar for the patch.

    - Accept whitespace inside requirement extras and parentheses.
      Thanks to sulaiman for the patch.

    - Keep multi-digit Python versions in ``split_filename()``. Thanks to
      Syed Ahnaf Raza for the patch.

    - Expand the wildcards in the directories before ``**`` in ``iglob()``, so
      that a pattern such as ``src/*/**`` matches the files below ``src/pkg``
      instead of nothing. Thanks to Chandan Kumar for the patch.

- version

    - Return no exact version for wildcard prefix constraints.
      Thanks to hassan for the patch.

    - Parse versions with many trailing-zero release segments in linear rather
      than quadratic time, so a crafted version string cannot stall the parser.
      Thanks to BHAWESHBHASKAR for the patch.

    - Accept separators before development release numbers.
      Thanks to Ivan for the patch.

    - Exclude only post-releases and pre-releases of V in >V and <V.
      Thanks to Chandan Kumar for the patch.

    - Keep the case of entrypoint names in ``read_exports()`` and ``write_exports()``.
      Thanks to Chandan Kumar for the patch.

    - Match the release of a version, not its text, in prefix and compatible-release
      comparisons. Thanks to Chandan Kumar for the patch.

- wheel

    - Look up the tags of a wheel in the set of compatible tags in
      ``is_compatible()``, rather than scan all the compatible tags.
      Thanks to Gal Be for the patch.

    - Fix path escape in Wheel.update(). Thanks to vdb for the report.

    - Include the earlier macOS releases in the compatible tags, so that wheels built for
      an older release, such as ``macosx_11_0_arm64`` or ``macosx_10_9_x86_64``, are
      compatible with a later one. Thanks to Chandan Kumar for the patch.


0.4.4
~~~~~

Released: 2026-10-16

- compat

    - Fixed a missing import. Thanks to Andrej730 for the patch.

- markers

    - Fixed #273: Enforce compatible-release bounds in environment markers.
      Thanks to Luochenchen for the patch.

- metadata

    - Fix #194: Add an urls property to expose project and home URLs. Thanks to
      Sinkleberg for the patch.

- scripts

    - Raise the correct exception when a launcher can't be written. Thanks to
      candygoogy for the patch.

    - Fix #144: Detect shell-script Python executables in ScriptMaker shebangs.
      Thanks to Alex Chen for the patch.

- util

    - Improve performance of export entry search to take linear time. Thanks to
      Brian Willows for the patch.

    - Use ``tarfile.data_filter`` rather than ``tarfile.tar_filter`` in ``unarchive()``
      when extraction filters are available, matching the Python 3.14 default. Path and
      link containment checks now use ``os.path.realpath`` and no longer fail with
      ``IndexError`` for members such as ``.`` or ``./``. Thanks to Kobain for the patch.

    - ``unarchive()`` now resolves member paths through symlinks seen earlier in the
      same archive, so a chain of individually harmless-looking links cannot be used
      to write outside the destination on Pythons without extraction filters. Thanks to
      Kobain for the patch.

- version

    - Improve NormalizedVersion by addressing correctness and performance gaps
      found by comparison with packaging. Thanks to Damian Shaw for the patch.

    - Improve SemanticVersion by comparing numeric prerelease identifiers,
      including those longer than 8 digits. Thanks to Muneeb Sheikh for the
      patch.

0.4.3
~~~~~

Released: 2026-06-12

- resources

    - Removed too-restrictive check for escaping resources.

0.4.2
~~~~~

Released: 2026-06-08

- locators

    - Fix URL percent-encoding using space-padding instead of zero-padding. Thanks to
      Kadir Can Ozden for the patch.

    - Harden decompression against malicious input. Thanks to tonghuaroot for the patch,
      which was adapted slightly.

- manifest

    - Use os.lstat in findall to correctly detect symlinked directories. Thanks to
      Kadir Can Ozden for the patch.

- metadata

    - Improve logic to incorporate newer metadata versions.

- resources

    - Ensure that constructed resource paths don't escape the package. Thanks to
      tonghuaroot for the patch.

- util

    - Fix #255: Update cache_from_source() for Python 3.15. Thanks to Victor Stinner
      for the patch.

    - Check during unarchiving that the destination directory isn't escaped via symlinks.
      Thanks to tonghuaroot for the patch.

    - Improved performance of normalize_name using dual replace. Thanks to
      Hugo van Kemenade for the patch.


- wheel

    - Add checks that installed files don't escape the installation directory. Thanks to
      tonghuaroot for the patch.

    - Add checks when mounting extensions to ensure path containment. Thanks to
      tonghuaroot for the patch.

0.4.1
~~~~~

Released: 2026-06-02

- scripts

    - Fix path traversal bug in handling entry points which allowed escaping the scripts directory.
      Thanks to tonghuaroot for the comprehensive report.

- tests

    - Fix #251: Change test function following a reorganization which happened in the Python stdlib.

0.4.0
~~~~~

Released: 2025-07-17

- markers

    - Add the ``interpret_parsed`` function.

- wheel

    - Fix #238: Add build tag to wheel metadata if specified.

    - Fix #243: Update to support free-threading version of Python (3.13t).

    - Fix #246: Support subdirectories in the dist-info directory. Thanks to Pieter P for the patch.

    - Fix #248: Fix path normalisation issue caused by the fix for #246.

    - Move import in script wrapper to "if __name__ == 'main'" clause.

- tests

    - Fix #245: Skip test_package_data if a SKIP_EXT_PACKAGE_DATA environment variable is present.

0.3.9
~~~~~

Released: 2024-10-09

- scripts

    - Merge #215: preload script wrappers on Windows to assist with a pip issue (thanks,
      Paul Moore).

    - Fix #220: Remove duplicated newline in shebang of windows launcher (thanks. A2uria).

    - Fix #230: Add handling for cross-compilation environments (thanks, Russell Keith-Magee).

- util

    - Fix #224: Do not use the absolute path to cache wheel extensions (thanks, Stewart Miles).

- wheel

    - Fix #222: Support mounting wheels that use extensions without an EXTENSIONS file (thanks,
      Stewart Miles).

    - Fix #225: Add support for wheel compatibility with the limited API (thanks, Stewart Miles).

0.3.8
~~~~~

Released: 2023-12-12

- markers

    - Fix #209: use legacy version implementation for Python versions.

- tests

    - Fix #204: use symlinks in venv creation during test.

    - Fix #208: handle deprecation removals in Python 3.13.

0.3.7
~~~~~

Released: 2023-07-17

- database

    - Handle newlines when parsing metadata.

- markers

    - Use version comparison logic for python_full_version. Thanks to Albert
      Peschar for the patch.

    - Simplify code with a set comprehension. Thanks to Christian Clauss for
      the patch.

- scripts

    - Fix shebang computation for source builds of Python. Thanks to Eli
      Schwartz for the patch.

- util

    - Extract tarfiles more safely by incorporating tarfile filters. Thanks to
      Petr Viktorin for the patch.

    - Check for 'has_cert' attribute before using it. Thanks to Lumir Balhar for
      the patch.

    - Fix #203: Handle parsing of export entries to allow script names such as
      "," or ",foo". Thanks to Flavio Amurrio for the report.

- versions

    - Fix #200: Improve conformance to PEP440. Thanks to GitHub user con-f-use
      for the report.

In addition to the above, an SPDX license identifier is now used.

0.3.6
~~~~~

Released: 2022-08-26

- scripts

    - Fixed #175: Updated launcher executables to better handle the relationship
      between launcher and child process in the Job API.

0.3.5
~~~~~

Released: 2022-07-14

- database

    - Fixed #170: Corrected implementation of ``get_required_dists()``.

- index

    - Updated coverage pragmas for tests relating to obsolete PyPI APIs.

- locators

    - Changed the default locator configuration.

- metadata

    - Updates in support of PEP 643 / Metadata 2.2.

- scripts

    - Updated launcher executables. Thanks to Michael Bikovitsky for his help with
      the launcher changes.

    - Fixed #164: Improved support for reproducible builds by allowing a fixed
      date/time to be inserted into created .exe files. Thanks to Somber Night for the
      patch.

- util

    - Fixed #161: Updated test case.

- wheel

    - Updated to write archive path of RECORD to RECORD instead of staging path.
      Thanks to Pieter Pas for the patch.

    - Fixed #169: Removed usage of deprecated imp module in favour of importlib.

    - Fixed #172: Compute ABI correctly for Python < 3.8.

In addition to the above, setup.py was replaced by setup.cfg and pyproject.toml.

0.3.4
~~~~~

Released: 2021-12-08

- database

    - Fixed #153: Raise warnings in get_distributions() if bad metadata seen, but keep
      going.

- markers

    - Fixed #154: Determine Python versions correctly for Python >= 3.10.

- scripts

    - Updated launcher executables.

Code relating to support for Python 2.6 was also removed.

0.3.3
~~~~~

Released: 2021-09-22

- compat

    - Fixed #152: Removed splituser() function which wasn't used and is deprecated.

- markers

    - Fixed #149: Handle version comparisons correctly in environment markers.

- scripts

    - Add ARM-64 launchers and support code to use them. Thanks to Niyas Sait and
      Adrian Vladu for their contributions.

- util

    - Fixed #148: Handle a single trailing comma following a version. Thanks to Blazej
      Floch for the report and suggested fix.

- version

    - Fixed #150: Fix incorrect handling of epochs.

- wheel

    - Reverted handling of tags for Python >= 3.10 (use 310 rather than 3_10). This is
      because PEP 641 was rejected.

- tests

    - Made changes relating to implementing CI using GitHub Actions.

0.3.2
~~~~~

Released: 2021-05-29

- locators

    - Fixed #141: removed unused regular expression.

- metadata

    - Fixed #140: allowed "Obsoletes" in more scenarios, to better handle faulty
      metadata already on PyPI.

- resources

    - Fixed #146: added entry for SourcelessFileLoader to the finder registry.

- scripts

    - Made the generation of scripts more configurable:

        - the ``variant_separator`` attribute can be set to determine the separator used
          between a script basename and its X.Y variant. The default value is ``'-'``
          and would result in a final script basename like ``'foo-X.Y'``, whereas
          setting it to ``''`` would result in a final script basename like
          ``'fooX.Y'``.

        - You can also subclass and override the ``get_script_filenames()`` method to
          provide a more customised set of file basenames.

- util

    - Fixed #140: allowed a trailing comma in constraints, to better handle faulty
      metadata already on PyPI.

    - Moved get_platform() logic from distutils to here.

    - Fixed #143: removed normcase() to avoid some problems on Windows.

- wheel

    - Dropped any trailing data when computing the Python tag.

    - Added support for manylinux tags.

    - Changed handling of tags for Python >= 3.10 (use 3_10 rather than 310).

    - Fixed #147: permission bits are now preserved on POSIX when installing from a
      wheel.

- tests

   - Fixed #139: improved handling of errors related to the test PyPI server.

0.3.1
~~~~~

Released: 2020-06-27

The repository has been migrated to Git. References to earlier changesets (commits) in
issue comments, etc. will be invalid.

- scripts

    - Fixed #132: Added documentation to help with relative interpreter paths. Thanks
      to Paul Kienzle for the patch.

    - Fixed #134: Allowed specifying a different target Python version when generating
      scripts.

    - Fixed #135: Exposed the ``enquote_executable`` function previously implemented
      as an internal function.

    - Addressed #138: Improved metadata support for newer metadata versions. Thanks to
      James Tocknell for the patch.

- wheel

    - Changed the output of flags in entry point definitions. Thanks to frostming (明希)
      for the patch.

    - Stopped writing JSON metadata. Only old-style metadata is written now.

0.3.0
~~~~~

Released: 2019-10-29

- database

    - Issue #102 (partial): modules attribute of InstalledDistribution was
      incorrectly computed as a list of bytes, rather than a list of str. This
      has now been corrected.

- locators

    - Updated Locator._get_digest to check PyPI JSON responses for a "digests"
      dictionary before trying "algo_digest" keys. Thanks to Jeffery To for the
      patch.

- scripts

    - Fixed #123: Improved error message if a resource isn't found.

    - Fixed #124: Stopped norm-casing the executable written into shebangs, as
      it doesn't work for some non-ASCII paths.

    - Fixed #125: Updated launchers with versions that correctly report errors
      containing non-ASCII characters. The updated launchers now also support
      relative paths (see http://bit.ly/2JxmOoi for more information).

    - Changed Python version handling to accommodate versions like e.g. 3.10
      (no longer assume a version X.Y where X and Y are single digits).

- util

    - Fixed #127: Allowed hyphens in flags in export specifications.

- wheel

    - Changed Python version handling to accommodate versions like e.g. 3.10
      (no longer assume a version X.Y where X and Y are single digits).


0.2.9
~~~~~

Released: 2019-05-14

- index

    - Updated default PyPI URL to https://pypi.org/pypi.

- locators

    - Updated default PyPI URL to https://pypi.org/pypi.

- metadata

    - Relaxed metadata format checks to ignore 'Provides'.

- scripts

    - Fixed #33, #34: Simplified script template.

    - Updated Windows launchers.

- util

    - Fixed #116: Corrected parsing of credentials from URLs.

- wheel

    - Fixed #115: Relaxed check for '..' in wheel archive entries by not
      checking filename parts, only directory segments.

    - Skip entries in archive entries ending with '/' (directories) when
      verifying or installing.

- docs

    - Updated default PyPI URL to https://pypi.org/pypi.

    - Commented out Disqus comment section.

    - Changed theme configuration.

    - Updated some out-of-date argument lists.

- tests

    - Updated default PyPI URL to https://pypi.org/pypi.

    - Preserved umask on POSIX across a test.


0.2.8
~~~~~

Released: 2018-10-01

- database

    - Fixed #108: Updated metadata scan to look for the METADATA file as well
      as the JSON formats.

- locators

    - Fixed #112: Handled wheel tags and platform-dependent downloads correctly
      in SimpleScrapingLocator.

- metadata

    - Fixed #107: Updated documentation on testing to include information on
      setting PYTHONHASHSEED.

- scripts

    - Fixed #111: Avoided unnecessary newlines in script preambles, which caused
      problems with detecting encoding declarations. Thanks to Wim Glenn for the
      report and patch.

- util

    - Fixed #109: Removed existing files (which might have been symlinks) before
      overwriting.


0.2.7
~~~~~

Released: 2018-04-16

- compat

    - Fixed #105: cache_from_source is now imported from importlib.util where
      available.

- database

    - Addressed #102: InstalledDistributions now have a modules attribute which
      is a list of top-level modules as read from top_level.txt, if that is in
      the distribution info.

- locators

    - Fixed #103: Thanks to Saulius Žemaitaitis for the patch.

- metadata

    - Added support for PEP 566 / Metadata 1.3.

- scripts

    - Fixed #104: Updated launcher binaries. Thanks to Atsushi Odagiri for
      the diagnosis and fix.


0.2.6
~~~~~

Released: 2017-10-28

- compat

    - Fixed #99: Updated to handle a case where sys.getfilesystemencoding()
      returns None.

- database

    - Fixed #97: Eliminated a crash in EggInfoDistribution.list_distinfo_files()
      which was caused by trying to open a non-existent file.

    - Handled a case where an installed distribution didn't have 'Provides:'
      metadata.

- locators

    - Fixed #96: SimpleScrapingLocator no longer fails prematurely when scraping
      links due to invalid versions.

- markers

    - Improved error messages issued when interpreting markers

- scripts

    - Improved the shebangs written into installed scripts when the interpreter
      path is very long or contains spaces (to cater for a limitation in shebang
      line parsing on Linux)

    - Updated launcher binaries.

- tests

    - Numerous test refinements, not detailed further here.


0.2.5
~~~~~

Released: 2017-05-06

- general

    - Changed regular expressions to be compatible with 3.6 as regards escape
      sequences. Thanks to Ville Skyttä for the patch.

    - closed some resource leaks related to XML-RPC proxies.

    - Removed Python 2.6 from the support list.

- locators

    - Made downloadability a factor in scoring URLs for preferences.

- markers

    - Replaced the implementation with code which parses requirements in
      accordance with PEP 508 and evaluates marker expressions according to
      PEP 508.

- util

    - Changed _csv_open to use utf-8 across all platforms on Python 3.x. Thanks
      to Alastair McCormack for the patch.

- wheel

    - Changed to look for metadata in metadata.json as well as pydist.json.

- version

    - Updated requirement parsing in version matchers to use the new
      PEP 508-compliant code.

- tests

    - Numerous test refinements, not detailed further here.


0.2.4
~~~~~

Released: 2016-09-30

- compat

    - Updated to not fail on import if SSL is unavailable.

- index

    - Switch from using gpg in preference to gpg2 for signing. This is
      to avoid gpg2's behaviour of prompting for passwords, which interferes
      with the tests on some machines.

- locators

    - Changed project name comparisons to follow PEP 503. Thanks to Steven
      Arcangeli for the patch.

    - Added errors queue to Locator.

- manifest

    - Changed match logic to work under Python 3.6, due to differences in
      how fnmatch.translate behaves.

- resources

    - Updated finder registry logic to reflect changes in Python 3.6.

- scripts

    - Fixed regular expression in generated script boilerplate.

- util

    - Updated to not fail on import if SSL is unavailable.

    - Added normalize_name for project name comparisons using PEP 503.

- tests

    - Updated to skip certain tests if SSL is unavailable.

    - Numerous other test refinements, not detailed further here.


0.2.3
~~~~~

Released: 2016-04-30

- util

    - Changed get_executable to return Unicode rather than bytes.

    - Fixed #84: Allow + character in output script names.

    - Relaxed too-stringent test looking for application/json in headers.

- wheel

    - sorted the entries in RECORD before writing to file.

- tests

    - Numerous test refinements, not detailed further here.


0.2.2
~~~~~

Released: 2016-01-30

- database

    - Issue #81: Added support for detecting distributions installed by wheel
      versions >= 0.23 (which use metadata.json rather than pydist.json).
      Thanks to Te-jé Rodgers for the patch.

- locators

    - Updated default PyPI URL to https://pypi.python.org/pypi

- metadata

    - Updated to use different formatting for description field for V1.1
      metadata.

    - Corrected "classifier" to "classifiers" in the mapping for V1.0
      metadata.

- scripts

    - Improved support for Jython when quoting executables in output scripts.

- util

    - Issue #77: Made the internal URL used for extended metadata fetches
      configurable via a module attribute.

    - Issue #78: Improved entry point parsing to handle leading spaces in
      ini-format files.

- docs

    - Numerous documentation updates, not detailed further here.

- tests

    - renamed environment variable SKIP_SLOW to SKIP_ONLINE in tests and
      applied to some more tests.

    - Numerous other test refinements, not detailed further here.


0.2.1
~~~~~

Released: 2015-07-07

- locators

    - Issue #58: Return a Distribution instance or None from ``locate()``.

    - Issue #59: Skipped special keys when looking for versions.

    - Improved behaviour of PyPIJSONLocator to be analogous to that of other
      locators.

- resource

    - Added resource iterator functionality.

- scripts

    - Issue #71: Updated launchers to decode shebangs using UTF-8. This allows
      non-ASCII pathnames to be correctly handled.

    - Ensured that the executable written to shebangs is normcased.

    - Changed ScriptMaker to work better under Jython.

- util

    - Changed the mode setting method to work better under Jython.

    - Changed get_executable() to return a normcased value.

- wheel

    - Handled multiple-architecture wheel filenames correctly.

- docs

    - Numerous documentation updates, not detailed further here.

- tests

    - Numerous test refinements, not detailed further here.


0.2.0
~~~~~

Released: 2014-12-17

- compat

    - Updated ``match_hostname`` to use the latest Python implementation.

- database

    - Added `download_urls` and `digests` attributes to ``Distribution``.

- locators

    - Issue #48: Fixed the problem of adding a tuple containing a set
      (unhashable) to a set, by wrapping with frozenset().

    - Issue #55: Return multiple download URLs for distributions, if
      available.

- manifest

    - Issue #57: Remove unhelpful warnings about pattern matches.

- metadata

    - Updated to reflect changes to PEP 426.

- resources

    - Issue #50: The type of the path needs to be preserved on 2.x.

- scripts

    - Updated (including launchers) to support providing arguments to
      interpreters in shebang lines.

    - The launcher sources are now included in the repository and the
      source distribution (they are to be found in the PC directory).

    - Added frames support in IronPython (patch by Pawel Jasinski).

    - Issue #51: encode shebang executable using utf-8 rather than fsencode.

- util

    - Removed reference to __PYVENV_LAUNCHER__ when determining executable
      for scripts (relevant only on macOS).

    - Updated to support changes to PEP 426.

- version

    - Updated to reflect changes to versioning proposed in PEP 440.

- wheel

    - Updated build() code to respect interpreter arguments in prebuilt
      scripts.

    - Updated to support changes to PEP 426 / PEP 440.

- docs

    - Numerous documentation updates, not detailed further here.

- tests

    - Numerous test refinements, not detailed further here.


0.1.9
~~~~~

Released: 2014-05-19

- index

    - Added ``keystore`` keyword argument to signing and verification
      APIs.

- scripts

    - Issue #47: Updated binary launchers to fix double-quoting bug where
      script executable paths have spaces.

- docs

    - Numerous documentation updates, not detailed further here.

- tests

    - Numerous test refinements, not detailed further here.


0.1.8
~~~~~

Released: 2014-03-18

- index

    - Improved thread-safety in SimpleScrapingLocator (issue #45).

    - Replaced absolute imports with relative ones.

    - Added ``search`` method to ``PackageIndex``.

- locators

    - Improved thread-safety in ``SimpleScrapingLocator`` (issue #45).

- metadata

    - Fixed bug in add_requirements implementation.

- resources

    - The ``Cache`` class was refactored into ``distlib.util.Cache``
      and ``distlib.resources.ResourceCache`` classes.

- scripts

    - Implement quoting for executables with spaces in them.

- util

    - Gained the ``Cache`` class, which is also used in ``distlib.wheel``.

- version

    - Allowed versions with a single numeric component and a local
      version component.

    - Adjusted pre-release computation for legacy versions to be the same as
      the logic in the setuptools documentation.

- wheel

    - Added ``verify``, ``update``, ``is_compatible`` and ``is_mountable``
      methods to the ``Wheel`` class.

    - Converted local version separators from '-' to '_' and back.

    - If SOABI not available, used Py_DEBUG, Py_UNICODE_SIZE and
      WITH_PYMALLOC to derive the ABI.

    - Added "exists" property to Wheel instances.

    - Factored out RECORD writing and zip building to separate methods.

    - Provided the ability to determine the location where extensions are
      extracted, by using the ``distlib.util.Cache`` class.

    - Avoided using ``pydist.json`` in 1.0 wheels (``bdist_wheel`` writes a
      non-conforming ``pydist.json``.)

    - Improved computation of compatible tags on macOS, and made COMPATIBLE_TAGS
      a set.

- _backport/sysconfig

    - Replaced an absolute import with a relative one.

- docs

    - Numerous documentation updates, not detailed further here.

- tests

    - Numerous test refinements, not detailed further here.


0.1.7
~~~~~

Released: 2014-01-16

- metadata

    - Added some more fields to the metadata for the index.

- resources

    - Use native literal string in cache path.

    - Issue #40: Now does path adjustments differently for files and zips.

- scripts

    - Improved checking for venvs when generating scripts.

- util

    - Issue #39: Fall back to temporary directory for cache if home directory
      unavailable.

- wheel

    - Use native literal string in cache path.

0.1.6
~~~~~

Released: 2013-12-31

- scripts

    - Updated binary launchers because the wrong variant was shipped
      with the previous release.

- version

    - Added support for local component in PEP 440 versions.

- tests

    - Numerous test refinements, not detailed further here.


0.1.5
~~~~~

Released: 2013-12-15

- compat

    - Changed source of import for unescape in Python >= 3.4.

- index

    - Used dummy_threading when threading isn't available.

    - Used https for default index.

- locators

    - Used dummy_threading when threading isn't available.

- scripts

    - Defaulted to setting script mode bits on POSIX.

    - Use uncompressed executable launchers, since some anti-virus
      products raise false positive errors.

- util

    - Used dummy_threading when threading isn't available.

- docs

    - Updated out-of-date links in overview.

- tests

    - Used dummy_threading when threading isn't available.


0.1.4
~~~~~

Released: 2013-10-31

- scripts

    - Updated the logic for finding the distlib package using a relative,
      rather than absolute method. This fixes a problem for pip, where
      distlib is kept in the pip.vendor.distlib package.

- _backport/sysconfig

    - The analogous change to that made for scripts, described above.

0.1.3
~~~~~

Released: 2013-10-18

- database

    - Added support for PEP 426 JSON metadata (pydist.json).

    - Generalised digests to support e.g. SHA256.

    - Fixed a bug in parsing legacy metadata from .egg directories.

    - Removed duplicated code relating to parsing "provides" fields.

- index

    - Changes relating to support for PEP 426 JSON metadata (pydist.json).

- locators

    - Changes relating to support for PEP 426 JSON metadata (pydist.json).

    - Fixed a bug in scoring download URLs for preference when multiple URLs
      are available.

    - The legacy scheme is used for the default locator.

    - Made changes relating to parsing "provides" fields.

    - Generalised digests to support e.g. SHA256.

    - If no release version is found for a requirement, prereleases are
      now considered even if not explicitly requested.

- markers

    - Added support for markers as specified in PEP 426.

- metadata

    - Added support for PEP 426 JSON metadata (pydist.json). The old
      metadata class is renamed to LegacyMetadata, and the (new)
      Metadata class wraps the JSON format (and also the legacy format,
      through LegacyMetadata).

    - Removed code which was only used if docutils was installed. This code
      implemented validation of .rst descriptions, which is not done in
      distlib.

- scripts

    - Updated the logic for writing executable files to deal as best we can
      with files which are already in use and hence cannot be deleted on
      Windows.

    - Changed the script generation when launchers are used to write a
      single executable which wraps a script (whether pre-built or generated)
      and includes a manifest to avoid UAC prompts on Windows.

    - Changed the interface for script generation options: the ``make`` and
      ``make_multiple`` methods of ``ScriptMaker`` now take an optional
      ``options`` dictionary.

- util

    - Added extract_by_key() to copy selected keys from one dict to another.

    - Added parse_name_and_version() for use in parsing "provides" fields.

    - Made split_filename more flexible.

- version

    - Added support for PEP 440 version matching.

    - Removed AdaptiveVersion, AdaptiveMatcher etc. as they don't add
      sufficient value to justify keeping them in.

- wheel

    - Added wheel_version kwarg to Wheel.build API.

    - Changed Wheel.install API (after consultation on distutils-sig).

    - Added support for PEP 426 JSON metadata (pydist.json).

    - Added lib_only flag to install() method.

- docs

    - Numerous documentation updates, not detailed further here.

- tests

    - Numerous test refinements, not detailed further here.


0.1.2
~~~~~

Released: 2013-04-30

- compat

    - Added BaseConfigurator backport for 2.6.

- database

    - Return RECORD path from write_installed_files (or None if dry_run).

    - Explicitly return None from write_shared_locations if dry run.

- metadata

    - Added missing condition in :meth:`~distlib.metadata.Metadata.todict`.

- scripts

    - Add variants and clobber flag for generation of foo/fooX/foo-X.Y.

    - Added .exe manifests for Windows.

- util

    - Regularised recording of written files.

    - Added Configurator.

- version

    - Tidyups, most suggested by Donald Stufft: Made key functions private,
      removed _Common class, removed checking for huge version numbers, made
      UnsupportedVersionError a ValueError.

- wheel

    - Replaced absolute import with relative.

    - Handle None return from write_shared_locations correctly.

    - Fixed bug in Mounter for extension modules not in sub-packages.

    - Made dylib-cache Python version-specific.

- docs

    - Numerous documentation updates, not detailed further here.

- tests

    - Numerous test refinements, not detailed further here.

- other

    - Corrected setup.py to ensure that sysconfig.cfg is included.


0.1.1
~~~~~

Released: 2013-03-22

- database

    - Updated requirements logic to use extras and environment markers.

    - Made it easier to subclass Distribution and EggInfoDistribution.

- locators

    - Added method to clear locator caches.

    - Added the ability to skip pre-releases.

- manifest

    - Fixed bug which caused side-effect when sorting a manifest.

- metadata

    - Updated to handle most 2.0 fields, though PEP 426 is still a draft.

    - Added the option to skip unset fields when writing.

- resources

    - Made separate subclasses ResourceBase, Resource and ResourceContainer
      from Resource. Thanks to Thomas Kluyver for the suggestion and patch.

- scripts

    - Fixed bug which prevented writing shebang lines correctly on Windows.

- util

    - Made get_cache_base more useful by parameterising the suffix to use.

    - Fixed a bug when reading CSV streams from .zip files under 3.x.

- version

    - Added is_prerelease property to versions.

    - Moved to PEP 426 version formats and sorting.

- wheel

    - Fixed CSV stream reading under 3.x and handled UTF-8 in zip entries
      correctly.

    - Added metadata and info properties, and updated the install method to
      return the installed distribution.

    - Added mount/unmount functionality.

    - Removed compatible_tags() function in favour of COMPATIBLE_TAGS
      attribute.

- docs

    - Numerous documentation updates, not detailed further here.

- tests

    - Numerous test refinements, not detailed further here.


0.1.0
~~~~~

Released: 2013-03-02

- Initial release.
