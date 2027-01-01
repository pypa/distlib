# -*- coding: utf-8 -*-
#
# Copyright (C) 2012-2026 Vinay Sajip.
# Licensed to the Python Software Foundation under a contributor agreement.
# See LICENSE.txt and CONTRIBUTORS.txt.
#
from io import BytesIO
from itertools import islice
import io
import os
import re
import shutil
import subprocess
try:
    import ssl
except ImportError:
    ssl = None
import sys
import tarfile
import tempfile
import textwrap
import time

from compat import unittest
from support import TempdirManager, DistlibTestCase, in_github_workflow

from distlib import DistlibException
from distlib.compat import cache_from_source
from distlib.util import (get_export_entry, ExportEntry, resolve, get_cache_base, path_to_cache_dir, zip_dir,
                          parse_credentials, ensure_slash, split_filename, EventMixin, Sequencer, unarchive, Progress,
                          iglob, RICH_GLOB, parse_marker, parse_requirement, get_extras, Configurator, read_exports,
                          write_exports, FileOperator, is_string_sequence, get_package_data, convert_path, PyPIRCFile)

HERE = os.path.dirname(os.path.abspath(__file__))
IN_GITHUB_WORKFLOW = in_github_workflow()


class TestContainer(object):

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs


class UtilTestCase(DistlibTestCase):

    def check_entry(self, entry, name, prefix, suffix, flags):
        self.assertEqual(entry.name, name)
        self.assertEqual(entry.prefix, prefix)
        self.assertEqual(entry.suffix, suffix)
        self.assertEqual(entry.flags, flags)

    def test_export_entry(self):
        self.assertIsNone(get_export_entry('foo.py'))
        self.assertIsNone(get_export_entry('foo.py='))
        for spec in ('foo=foo:main', 'foo =foo:main', 'foo= foo:main', 'foo = foo:main'):
            self.check_entry(get_export_entry(spec), 'foo', 'foo', 'main', [])
        self.check_entry(get_export_entry('foo=foo.bar:main'), 'foo', 'foo.bar', 'main', [])
        self.check_entry(get_export_entry('foo=foo.bar:main [a]'), 'foo', 'foo.bar', 'main', ['a'])
        # See issue #127 - allow hyphens
        self.check_entry(get_export_entry('foo=foo.bar:main [with-foo]'), 'foo', 'foo.bar', 'main', ['with-foo'])
        self.check_entry(get_export_entry('foo=foo.bar:main [a, with-foo]'), 'foo', 'foo.bar', 'main',
                         ['a', 'with-foo'])
        self.check_entry(get_export_entry('foo=foo.bar:main [with-foo,with-bar=b]'), 'foo', 'foo.bar', 'main',
                         ['with-foo', 'with-bar=b'])
        self.check_entry(get_export_entry('foo=foo.bar:main [ a ]'), 'foo', 'foo.bar', 'main', ['a'])
        self.check_entry(get_export_entry('foo=foo.bar:main [a=b, c=d,e, f=g]'), 'foo', 'foo.bar', 'main',
                         ['a=b', 'c=d', 'e', 'f=g'])
        self.check_entry(get_export_entry('foo=foo.bar:main [a=9, 9=8,e, f9=g8]'), 'foo', 'foo.bar', 'main',
                         ['a=9', '9=8', 'e', 'f9=g8'])
        self.check_entry(get_export_entry('foo=foo.bar:main[x]'), 'foo', 'foo.bar', 'main', ['x'])
        self.check_entry(get_export_entry('foo=abc'), 'foo', 'abc', None, [])
        self.check_entry(get_export_entry('smc++ = smcpp.frontend:console'), 'smc++', 'smcpp.frontend', 'console', [])
        # See issue #203 - correct name parsing to allow non-name-like names like ","
        self.check_entry(get_export_entry(', = comma:main'), ',', 'comma', 'main', [])
        self.check_entry(get_export_entry(',comma = comma:main'), ',comma', 'comma', 'main', [])

        self.assertRaises(DistlibException, get_export_entry, 'foo=foo.bar:x:y')
        self.assertRaises(DistlibException, get_export_entry, 'foo=foo.bar:x [')
        self.assertRaises(DistlibException, get_export_entry, 'foo=foo.bar:x ]')
        self.assertRaises(DistlibException, get_export_entry, 'foo=foo.bar:x []')
        self.assertRaises(DistlibException, get_export_entry, 'foo=foo.bar:x [\\]')
        self.assertRaises(DistlibException, get_export_entry, 'foo=foo.bar:x [a=]')
        self.assertRaises(DistlibException, get_export_entry, 'foo=foo.bar:x [a,]')
        self.assertRaises(DistlibException, get_export_entry, 'foo=foo.bar:x [a,,b]')
        self.assertRaises(DistlibException, get_export_entry, 'foo=foo.bar:x [a b]')

    def test_export_entry_long_invalid_name(self):
        # Searching for an entry used to rescan a long name from every position
        # in it when the value was not a valid callable: ~10 s for 32000 chars.
        for spec in ('a' * 32000 + ' = -', ' ' * 32000 + 'x', '=' * 32000):
            start = time.time()
            self.assertIsNone(get_export_entry(spec))
            self.assertLess(time.time() - start, 1)
        start = time.time()
        self.assertRaises(DistlibException, get_export_entry, '[a' * 16000 + ' = -')
        self.assertLess(time.time() - start, 1)
        self.check_entry(get_export_entry('a' * 32000 + ' = foo:main'), 'a' * 32000, 'foo', 'main', [])

    def test_resolve(self):
        import logging
        import logging.handlers
        self.assertIs(resolve('logging', None), logging)
        self.assertIs(resolve('logging.handlers', None), logging.handlers)
        self.assertIs(resolve('logging', 'root'), logging.root)
        self.assertEqual(resolve('logging', 'root.debug'), logging.root.debug)

    def test_cache_base(self):
        actual = get_cache_base()
        if os.name == 'nt' and 'LOCALAPPDATA' in os.environ:
            expected = os.path.expandvars('$localappdata')
        else:
            expected = os.path.expanduser('~')
        expected = os.path.join(expected, '.distlib')
        self.assertEqual(expected, actual)
        self.assertTrue(os.path.isdir(expected))

    @unittest.skipIf(os.name != 'posix', 'Test is only valid for POSIX')
    def test_path_to_cache_dir_posix(self):
        self.assertEqual(path_to_cache_dir('/home/user/some-file.zip'), '--home--user--some-file.zip.cache')
        self.assertEqual(
            path_to_cache_dir('path/to/some-file.zip'),
            os.path.splitext(path_to_cache_dir(os.path.dirname(HERE)))[0] + '--path--to--some-file.zip.cache')
        self.assertEqual(path_to_cache_dir('path/to/some-file.zip', use_abspath=False), 'path--to--some-file.zip.cache')

    @unittest.skipIf(os.name != 'nt', 'Test is only valid for Windows')
    def test_path_to_cache_dir_nt(self):
        self.assertEqual(path_to_cache_dir(r'c:\Users\User\Some-File.zip'), 'c-----Users--User--Some-File.zip.cache')

    def test_parse_credentials(self):
        cases = (
            ('example.com', (None, None, 'example.com')),
            ('user@example.com', ('user', None, 'example.com')),
            ('user:pwd@example.com', ('user', 'pwd', 'example.com')),
            ('user:@example.com', ('user', '', 'example.com')),
            ('user:pass@word@example.com', ('user', 'pass@word', 'example.com')),
            ('user:pass:word@example.com', ('user', 'pass:word', 'example.com')),
            ('user%3Aname:%23%5E%40@example.com', ('user:name', '#^@', 'example.com')),
        )

        for s, expected in cases:
            self.assertEqual(parse_credentials(s), expected)

    def test_ensure_slash(self):
        self.assertEqual(ensure_slash(''), '/')
        self.assertEqual(ensure_slash('/'), '/')
        self.assertEqual(ensure_slash('abc'), 'abc/')
        self.assertEqual(ensure_slash('def/'), 'def/')

    def test_split_filename(self):
        self.assertIsNone(split_filename('abl.jquery'))
        self.assertEqual(split_filename('abl.jquery-1.4.2-2'), ('abl.jquery', '1.4.2-2', None))
        self.assertEqual(split_filename('python-gnupg-0.1'), ('python-gnupg', '0.1', None))
        self.assertEqual(split_filename('baklabel-1.0.3-2729-py3.2'), ('baklabel', '1.0.3-2729', '3.2'))
        self.assertEqual(split_filename('baklabel-1.0.3-2729-py27'), ('baklabel', '1.0.3-2729', '27'))
        self.assertEqual(split_filename('baklabel-1.0.3-2729-py3.11'), ('baklabel', '1.0.3-2729', '3.11'))
        self.assertEqual(split_filename('baklabel-1.0.3-2729-py310'), ('baklabel', '1.0.3-2729', '310'))
        self.assertEqual(split_filename('greenlet-0.4.0-py3.12-win32'), ('greenlet', '0.4.0', '3.12'))
        self.assertEqual(split_filename('advpy-0.99b'), ('advpy', '0.99b', None))
        self.assertEqual(split_filename('asv_files-dev-20120501-01', 'asv_files'),
                         ('asv_files', 'dev-20120501-01', None))
        self.assertEqual(split_filename('greenlet-0.4.0-py27-win32'), ('greenlet', '0.4.0', '27'))
        self.assertEqual(split_filename('greenlet-0.4.0-py27-linux_x86_64'), ('greenlet', '0.4.0', '27'))
        self.assertEqual(split_filename('django-altuser-v0.6.8'), ('django-altuser', 'v0.6.8', None))
        self.assertEqual(split_filename('youtube_dl_server-alpha.1'), ('youtube_dl_server', 'alpha.1', None))
        self.assertEqual(split_filename('pytest-xdist-dev'), ('pytest-xdist', 'dev', None))
        self.assertEqual(split_filename('pytest_xdist-0.1_myfork', None), ('pytest_xdist', '0.1_myfork', None))
        self.assertEqual(split_filename('pytest_xdist-0.1_myfork', 'pytest-xdist'),
                         ('pytest_xdist', '0.1_myfork', None))
        self.assertEqual(split_filename('pytest_xdist-0.1_myfork', 'pytest_dist'), ('pytest_xdist', '0.1_myfork', None))

    def test_convert_path(self):
        CP = convert_path
        if os.sep == '/':
            d = os.path.dirname(__file__)
            self.assertEqual(CP(d), d)
        else:
            self.assertEqual(CP(''), '')
            self.assertRaises(ValueError, CP, '/foo')
            self.assertRaises(ValueError, CP, 'foo/')

    def test_event_subscriber_can_unsubscribe_during_publication(self):
        events = EventMixin()

        def once(event):
            events.remove(event, once)
            return 'once'

        def always(event):
            return event

        events.add('change', once)
        events.add('change', always)

        self.assertEqual(events.publish('change'), ['once', 'change'])
        self.assertEqual(events.publish('change'), ['change'])

    def test_events(self):
        collected = []

        def handler1(e, *args, **kwargs):
            collected.append((1, e, args, kwargs))

        def handler2(e, *args, **kwargs):
            collected.append((2, e, args, kwargs))

        def handler3(e, *args, **kwargs):
            if not args:
                raise NotImplementedError('surprise!')
            collected.append((3, e, args, kwargs))
            return (args, kwargs)

        e = EventMixin()
        e.add('A', handler1)
        self.assertRaises(ValueError, e.remove, 'B', handler1)

        cases = (
            ((1, 2), {
                'buckle': 'my shoe'
            }),
            ((3, 4), {
                'shut': 'the door'
            }),
        )

        for case in cases:
            e.publish('A', *case[0], **case[1])
            e.publish('B', *case[0], **case[1])

        for actual, source in zip(collected, cases):
            self.assertEqual(actual, (1, 'A') + source[:1] + source[1:])

        collected = []
        e.add('B', handler2)

        self.assertEqual(tuple(e.get_subscribers('A')), (handler1, ))
        self.assertEqual(tuple(e.get_subscribers('B')), (handler2, ))
        self.assertEqual(tuple(e.get_subscribers('C')), ())

        for case in cases:
            e.publish('A', *case[0], **case[1])
            e.publish('B', *case[0], **case[1])

        actuals = islice(collected, 0, None, 2)
        for actual, source in zip(actuals, cases):
            self.assertEqual(actual, (1, 'A') + source[:1] + source[1:])

        actuals = islice(collected, 1, None, 2)
        for actual, source in zip(actuals, cases):
            self.assertEqual(actual, (2, 'B') + source[:1] + source[1:])

        e.remove('B', handler2)

        collected = []

        for case in cases:
            e.publish('A', *case[0], **case[1])
            e.publish('B', *case[0], **case[1])

        for actual, source in zip(collected, cases):
            self.assertEqual(actual, (1, 'A') + source[:1] + source[1:])

        e.add('C', handler3)

        collected = []
        returned = []

        for case in cases:
            returned.extend(e.publish('C', *case[0], **case[1]))
            returned.extend(e.publish('C'))

        for actual, source in zip(collected, cases):
            self.assertEqual(actual, (3, 'C') + source[:1] + source[1:])

        self.assertEqual(tuple(islice(returned, 1, None, 2)), (None, None))
        actuals = islice(returned, 0, None, 2)
        for actual, expected in zip(actuals, cases):
            self.assertEqual(actual, expected)

    def test_sequencer_basic(self):
        seq = Sequencer()

        steps = (('check', 'sdist'), ('check', 'register'), ('check', 'sdist'), ('check', 'register'),
                 ('register', 'upload_sdist'), ('sdist', 'upload_sdist'), ('check', 'build_clibs'),
                 ('build_clibs', 'build_ext'), ('build_ext', 'build_py'), ('build_py', 'build_scripts'),
                 ('build_scripts', 'build'), ('build', 'test'), ('register', 'upload_bdist'), ('build', 'upload_bdist'),
                 ('build', 'install_headers'), ('install_headers', 'install_lib'), ('install_lib', 'install_scripts'),
                 ('install_scripts', 'install_data'), ('install_data', 'install_distinfo'), ('install_distinfo',
                                                                                             'install'))

        for pred, succ in steps:
            seq.add(pred, succ)

        # Note: these tests are sensitive to dictionary ordering
        # but work under Python 2.6, 2.7, 3.2, 3.3, 3.4 and PyPy 2.5
        cases = (
            ('check', ['check']),
            ('register', ['check', 'register']),
            ('sdist', ['check', 'sdist']),
            ('build_clibs', ['check', 'build_clibs']),
            ('build_ext', ['check', 'build_clibs', 'build_ext']),
            ('build_py', ['check', 'build_clibs', 'build_ext', 'build_py']),
            ('build_scripts', ['check', 'build_clibs', 'build_ext', 'build_py', 'build_scripts']),
            ('build', ['check', 'build_clibs', 'build_ext', 'build_py', 'build_scripts', 'build']),
            ('test', ['check', 'build_clibs', 'build_ext', 'build_py', 'build_scripts', 'build', 'test']),
            ('install_headers',
             ['check', 'build_clibs', 'build_ext', 'build_py', 'build_scripts', 'build', 'install_headers']),
            ('install_lib', [
                'check', 'build_clibs', 'build_ext', 'build_py', 'build_scripts', 'build', 'install_headers',
                'install_lib'
            ]),
            ('install_scripts', [
                'check', 'build_clibs', 'build_ext', 'build_py', 'build_scripts', 'build', 'install_headers',
                'install_lib', 'install_scripts'
            ]),
            ('install_data', [
                'check', 'build_clibs', 'build_ext', 'build_py', 'build_scripts', 'build', 'install_headers',
                'install_lib', 'install_scripts', 'install_data'
            ]),
            ('install_distinfo', [
                'check', 'build_clibs', 'build_ext', 'build_py', 'build_scripts', 'build', 'install_headers',
                'install_lib', 'install_scripts', 'install_data', 'install_distinfo'
            ]),
            ('install', [
                'check', 'build_clibs', 'build_ext', 'build_py', 'build_scripts', 'build', 'install_headers',
                'install_lib', 'install_scripts', 'install_data', 'install_distinfo', 'install'
            ]),
            ('upload_sdist', (['check', 'register', 'sdist',
                               'upload_sdist'], ['check', 'sdist', 'register', 'upload_sdist'])),
            ('upload_bdist',
             (['check', 'build_clibs', 'build_ext', 'build_py', 'build_scripts', 'build', 'register', 'upload_bdist'],
              ['check', 'build_clibs', 'build_ext', 'build_py', 'build_scripts', 'register', 'build', 'upload_bdist'])),
        )

        for final, expected in cases:
            actual = list(seq.get_steps(final))
            if isinstance(expected, tuple):
                self.assertIn(actual, expected)
            else:
                self.assertEqual(actual, expected)

        dot = seq.dot
        expected = '''
        digraph G {
          check -> build_clibs;
          install_lib -> install_scripts;
          register -> upload_bdist;
          build -> upload_bdist;
          build_ext -> build_py;
          install_scripts -> install_data;
          check -> sdist;
          check -> register;
          build -> install_headers;
          install_data -> install_distinfo;
          sdist -> upload_sdist;
          register -> upload_sdist;
          install_distinfo -> install;
          build -> test;
          install_headers -> install_lib;
          build_py -> build_scripts;
          build_clibs -> build_ext;
          build_scripts -> build;
        }
        '''
        expected = textwrap.dedent(expected).strip().splitlines()
        actual = dot.splitlines()
        self.assertEqual(expected[0], actual[0])
        self.assertEqual(expected[-1], actual[-1])
        self.assertEqual(set(expected[1:-1]), set(actual[1:-1]))
        actual = seq.strong_connections
        expected = (
            [('test', ), ('upload_bdist', ), ('install', ), ('install_distinfo', ), ('install_data', ),
             ('install_scripts', ), ('install_lib', ), ('install_headers', ), ('build', ), ('build_scripts', ),
             ('build_py', ), ('build_ext', ), ('build_clibs', ), ('upload_sdist', ), ('sdist', ), ('register', ),
             ('check', )],
            [('install', ), ('install_distinfo', ), ('install_data', ), ('install_scripts', ), ('install_lib', ),
             ('install_headers', ), ('test', ), ('upload_bdist', ), ('build', ), ('build_scripts', ), ('build_py', ),
             ('build_ext', ), ('build_clibs', ), ('upload_sdist', ), ('sdist', ), ('register', ), ('check', )],
            [('upload_sdist', ), ('sdist', ), ('install', ), ('install_distinfo', ), ('install_data', ),
             ('upload_bdist', ), ('register', ), ('install_scripts', ), ('install_lib', ), ('install_headers', ),
             ('test', ), ('build', ), ('build_scripts', ), ('build_py', ), ('build_ext', ), ('build_clibs', ),
             ('check', )],
            # Next case added for PyPy
            [('upload_sdist', ), ('sdist', ), ('upload_bdist', ), ('register', ), ('test', ), ('install', ),
             ('install_distinfo', ), ('install_data', ),
             ('install_scripts', ), ('install_lib', ), ('install_headers', ), ('build', ), ('build_scripts', ),
             ('build_py', ), ('build_ext', ), ('build_clibs', ), ('check', )],
            # Next case added for Python 3.6
            [('upload_sdist', ), ('sdist', ), ('upload_bdist', ), ('register', ), ('install', ), ('install_distinfo', ),
             ('install_data', ), ('install_scripts', ), ('install_lib', ), ('install_headers', ), ('test', ),
             ('build', ), ('build_scripts', ), ('build_py', ), ('build_ext', ), ('build_clibs', ), ('check', )],
            # Next case added for Python 3.11
            [('upload_sdist', ), ('sdist', ), ('install', ), ('install_distinfo', ), ('install_data', ),
             ('install_scripts', ), ('install_lib', ), ('install_headers', ), ('test', ), ('upload_bdist', ),
             ('build', ), ('build_scripts', ), ('build_py', ), ('build_ext', ), ('build_clibs', ), ('register', ),
             ('check', )])
        self.assertIn(actual, expected)

    def test_sequencer_shared_predecessor(self):
        seq = Sequencer()
        edges = (('B', 'A'), ('A', 'F'), ('A', 'D'), ('D', 'C'), ('C', 'F'))
        for pred, succ in edges:
            seq.add(pred, succ)
        seq.add('A', 'other')

        steps = list(seq.get_steps('F'))
        self.assertEqual(sorted(steps), ['A', 'B', 'C', 'D', 'F'])
        for pred, succ in edges:
            self.assertLess(steps.index(pred), steps.index(succ))

    def test_sequencer_cycle(self):
        seq = Sequencer()
        seq.add('A', 'B')
        seq.add('B', 'C')
        seq.add('C', 'D')
        self.assertEqual(list(seq.get_steps('D')), ['A', 'B', 'C', 'D'])
        seq.add('C', 'A')
        self.assertEqual(list(seq.get_steps('D')), ['C', 'A', 'B', 'D'])
        self.assertEqual(list(seq.get_steps('C')), ['A', 'B', 'C'])
        self.assertFalse(seq.is_step('E'))
        self.assertRaises(ValueError, seq.get_steps, 'E')
        seq.add_node('E')
        self.assertTrue(seq.is_step('E'))
        self.assertEqual(list(seq.get_steps('E')), ['E'])
        seq.remove_node('E')
        self.assertFalse(seq.is_step('E'))
        self.assertRaises(ValueError, seq.get_steps, 'E')
        seq.remove('C', 'A')
        self.assertEqual(list(seq.get_steps('D')), ['A', 'B', 'C', 'D'])

    def test_sequencer_removal(self):
        seq = Sequencer()
        seq.add('A', 'B')
        seq.add('B', 'C')
        seq.add('C', 'D')
        preds = {'B': set(['A']), 'C': set(['B']), 'D': set(['C'])}
        succs = {'A': set(['B']), 'B': set(['C']), 'C': set(['D'])}
        self.assertEqual(seq._preds, preds)
        self.assertEqual(seq._succs, succs)
        seq.remove_node('C')
        self.assertEqual(seq._preds, preds)
        self.assertEqual(seq._succs, succs)
        seq.remove_node('C', True)
        self.assertEqual(seq._preds, {'B': set(['A'])})
        self.assertEqual(seq._succs, {'A': set(['B'])})

    def test_unarchive(self):
        import io, zipfile, tarfile

        good_archives = (
            ('good.zip', zipfile.ZipFile, 'r', 'namelist'),
            ('good.tar', tarfile.open, 'r', 'getnames'),
            ('good.tar.gz', tarfile.open, 'r:gz', 'getnames'),
            ('good.tar.bz2', tarfile.open, 'r:bz2', 'getnames'),
        )
        bad_archives = ('bad.zip', 'bad.tar', 'bad.tar.gz', 'bad.tar.bz2')

        # Test "evil" tarball on 3.12 *or* on Python with PEP-706 backported
        if sys.version_info > (3, 12) or hasattr(tarfile, 'data_filter'):
            bad_archives += ('evil.tar.gz', )

        for name, cls, mode, lister in good_archives:
            td = tempfile.mkdtemp()
            archive = None
            try:
                name = os.path.join(HERE, name)
                unarchive(name, td)
                archive = cls(name, mode)
                names = getattr(archive, lister)()
                for name in names:
                    p = os.path.join(td, name)
                    self.assertTrue(os.path.exists(p))
            finally:
                shutil.rmtree(td)
                if archive:
                    archive.close()

        for name in bad_archives:
            name = os.path.join(HERE, name)
            td = tempfile.mkdtemp()
            try:
                # OSError is raised on Windows on CPython 3.13, pypy-3.11
                self.assertRaises((OSError, ValueError), unarchive, name, td)
            finally:
                shutil.rmtree(td)

        # A tar member name being inside dest_dir says nothing about where a
        # symlink/hardlink member *points*. A link whose target escapes
        # dest_dir is the dangerous primitive: a subsequent member written
        # *through* that link (or the link itself being followed later) drops
        # data outside the destination. unarchive(check=True) must reject any
        # archive that contains such a link, and must not create an escaping
        # link or file on disk.
        #
        # Note on Python versions: unarchive() installs tarfile.tar_filter
        # as its extraction filter on Pythons that support PEP-706 (3.12+,
        # or backports). tar_filter permits symlinks/hardlinks whose *target*
        # escapes the destination (only the stricter data_filter rejects
        # those), so the escaping link is created even there. On 3.8 - 3.11
        # there are no extraction filters at all. In every case unarchive's
        # own link check is the guard this test relies on, so the test holds
        # across all supported Pythons.

        def make_link_tar(path, linktype, linkname, with_payload):
            with tarfile.open(path, 'w:gz') as tf:
                ti = tarfile.TarInfo('link')
                ti.type = linktype
                ti.linkname = linkname
                tf.addfile(ti)
                if with_payload:
                    data = b'PWNED'
                    fi = tarfile.TarInfo('link/escaped.txt')
                    fi.size = len(data)
                    tf.addfile(fi, io.BytesIO(data))

        abs_target = os.path.join(tempfile.gettempdir(), 'distlib_unarchive_escape_target')
        cases = (
            ('relative symlink', tarfile.SYMTYPE, '../../../../distlib_unarchive_escape_target', True),
            ('absolute symlink', tarfile.SYMTYPE, abs_target, False),
            ('relative hardlink', tarfile.LNKTYPE, '../../../../distlib_unarchive_escape_target', False),
        )
        for label, linktype, linkname, with_payload in cases:
            work = tempfile.mkdtemp()
            try:
                arc = os.path.join(work, 'evil.tar.gz')
                make_link_tar(arc, linktype, linkname, with_payload)
                dest = os.path.join(work, 'dest')
                os.mkdir(dest)
                # unarchive must refuse the archive ...
                self.assertRaises((OSError, ValueError, DistlibException), unarchive, arc, dest, check=True)
                # ... and must not have planted an escaping link inside dest.
                linkpath = os.path.join(dest, 'link')
                if os.path.islink(linkpath):
                    self.fail('%s: escaping link was created: %r -> %r' % (label, linkpath, os.readlink(linkpath)))
                # ... and no payload may have escaped outside dest.
                escaped = os.path.normpath(os.path.join(dest, linkname, 'escaped.txt'))
                self.assertFalse(os.path.exists(escaped), '%s: file escaped to %r' % (label, escaped))
            finally:
                shutil.rmtree(work)

    def test_unarchive_explicit_format(self):
        # The tarfile mode was only picked when the format came from the
        # filename, so an explicit format raised UnboundLocalError.
        formats = (
            ('good.tar.gz', 'tgz'),
            ('good.tar.bz2', 'tbz'),
            ('good.tar', 'tar'),
            ('good.zip', 'zip'),
        )
        for fn, fmt in formats:
            td = tempfile.mkdtemp()
            try:
                name = os.path.join(HERE, fn)
                unarchive(name, td, format=fmt)
                for member in ('file1.txt', 'subdir/subsubdir/file3.txt'):
                    p = os.path.join(td, *member.split('/'))
                    self.assertTrue(os.path.isfile(p), '%s: %s not extracted' % (fmt, member))
            finally:
                shutil.rmtree(td)
        td = tempfile.mkdtemp()
        try:
            name = os.path.join(HERE, 'good.tar')
            self.assertRaises(ValueError, unarchive, name, td, format='rar')
        finally:
            shutil.rmtree(td)

    def _make_tar(self, path, members):
        with tarfile.open(path, 'w') as tf:
            for ti, data in members:
                tf.addfile(ti, io.BytesIO(data) if data is not None else None)

    def test_unarchive_dot_member(self):
        # GNU tar commonly emits a './' directory member.
        work = tempfile.mkdtemp()
        try:
            arc = os.path.join(work, 'dot.tar')
            d = tarfile.TarInfo('./')
            d.type = tarfile.DIRTYPE
            d.mode = 0o755
            f = tarfile.TarInfo('./hello.txt')
            f.size = 5
            self._make_tar(arc, [(d, None), (f, b'hello')])
            dest = os.path.join(work, 'dest')
            os.mkdir(dest)
            unarchive(arc, dest)
            self.assertTrue(os.path.isfile(os.path.join(dest, 'hello.txt')))
        finally:
            shutil.rmtree(work)

    def test_unarchive_escaping_symlink(self):
        work = tempfile.mkdtemp()
        try:
            arc = os.path.join(work, 'sym.tar')
            ti = tarfile.TarInfo('sub/link')
            ti.type = tarfile.SYMTYPE
            ti.linkname = '../../outside'
            self._make_tar(arc, [(ti, None)])
            dest = os.path.join(work, 'dest')
            os.mkdir(dest)
            self.assertRaises((OSError, ValueError), unarchive, arc, dest)
            self.assertFalse(os.path.lexists(os.path.join(dest, 'sub', 'link')))
        finally:
            shutil.rmtree(work)

    @unittest.skipUnless(hasattr(tarfile, 'data_filter'), 'requires tarfile extraction filters')
    def test_unarchive_rejects_special_files(self):
        for label, ttype in (('fifo', tarfile.FIFOTYPE), ('chardev', tarfile.CHRTYPE),
                             ('blockdev', tarfile.BLKTYPE)):
            work = tempfile.mkdtemp()
            try:
                arc = os.path.join(work, 'special.tar')
                ti = tarfile.TarInfo('special')
                ti.type = ttype
                self._make_tar(arc, [(ti, None)])
                dest = os.path.join(work, 'dest')
                os.mkdir(dest)
                self.assertRaises(ValueError, unarchive, arc, dest)
                self.assertFalse(os.path.lexists(os.path.join(dest, 'special')), label)
            finally:
                shutil.rmtree(work)

    @unittest.skipUnless(hasattr(tarfile, 'data_filter'), 'requires tarfile extraction filters')
    def test_unarchive_absolute_symlink_unchecked(self):
        # Even with check=False, data_filter must reject absolute links.
        work = tempfile.mkdtemp()
        try:
            arc = os.path.join(work, 'abs.tar')
            ti = tarfile.TarInfo('abslink')
            ti.type = tarfile.SYMTYPE
            ti.linkname = os.path.join(work, 'outside')
            self._make_tar(arc, [(ti, None)])
            dest = os.path.join(work, 'dest')
            os.mkdir(dest)
            self.assertRaises(ValueError, unarchive, arc, dest, check=False)
            self.assertFalse(os.path.lexists(os.path.join(dest, 'abslink')))
        finally:
            shutil.rmtree(work)

    def test_unarchive_chained_symlink(self):
        # a -> . then a/b -> .. looks safe lexically, but a/b really points
        # at dest's parent; a/b/file must be rejected even without filters.
        work = tempfile.mkdtemp()
        try:
            arc = os.path.join(work, 'chain.tar')
            a = tarfile.TarInfo('a')
            a.type = tarfile.SYMTYPE
            a.linkname = '.'
            b = tarfile.TarInfo('a/b')
            b.type = tarfile.SYMTYPE
            b.linkname = '..'
            f = tarfile.TarInfo('a/b/distlib_poc_marker.txt')
            f.size = 4
            self._make_tar(arc, [(a, None), (b, None), (f, b'PWND')])
            dest = os.path.join(work, 'dest')
            os.mkdir(dest)
            self.assertRaises(ValueError, unarchive, arc, dest, check=True)
            self.assertFalse(os.path.exists(os.path.join(work, 'distlib_poc_marker.txt')))
        finally:
            shutil.rmtree(work)

    def test_unarchive_symlink_changed_by_later_link(self):
        # a -> x/b/../.. resolves to dest while x/b is a plain name, but the
        # later x/b -> . makes a point at dest's parent. a/file must be
        # rejected even without filters.
        work = tempfile.mkdtemp()
        try:
            arc = os.path.join(work, 'later.tar')
            x = tarfile.TarInfo('x')
            x.type = tarfile.DIRTYPE
            a = tarfile.TarInfo('a')
            a.type = tarfile.SYMTYPE
            a.linkname = 'x/b/../..'
            b = tarfile.TarInfo('x/b')
            b.type = tarfile.SYMTYPE
            b.linkname = '.'
            f = tarfile.TarInfo('a/distlib_poc_marker.txt')
            f.size = 4
            self._make_tar(arc, [(x, None), (a, None), (b, None), (f, b'PWND')])
            dest = os.path.join(work, 'dest')
            os.mkdir(dest)
            self.assertRaises(ValueError, unarchive, arc, dest, check=True)
            self.assertFalse(os.path.exists(os.path.join(work, 'distlib_poc_marker.txt')))
            # The link alone, with no member written through it, is rejected too.
            self._make_tar(arc, [(x, None), (a, None), (b, None)])
            shutil.rmtree(dest)
            os.mkdir(dest)
            self.assertRaises(ValueError, unarchive, arc, dest, check=True)
        finally:
            shutil.rmtree(work)

    def test_unarchive_symlink_loop(self):
        work = tempfile.mkdtemp()
        try:
            arc = os.path.join(work, 'loop.tar')
            a = tarfile.TarInfo('a')
            a.type = tarfile.SYMTYPE
            a.linkname = 'b'
            b = tarfile.TarInfo('b')
            b.type = tarfile.SYMTYPE
            b.linkname = 'a'
            self._make_tar(arc, [(a, None), (b, None)])
            dest = os.path.join(work, 'dest')
            os.mkdir(dest)
            self.assertRaises((OSError, ValueError), unarchive, arc, dest, check=True)
        finally:
            shutil.rmtree(work)

    # @unittest.skipUnless(os.name == 'nt', 'Test is only valid for Windows')
    # def test_unarchive_diagnostic(self):
        # work = tempfile.mkdtemp()
        # try:
            # os.mkdir(os.path.join(work, 'x'))
            # os.mkdir(os.path.join(work, 'y'))

            # # Create a symlink whose target doesn't exist yet.
            # os.symlink(
                # 'x/b',
                # os.path.join(work, 'a'),
                # target_is_directory=True
            # )

            # print('\na is symlink:', os.path.islink(os.path.join(work, 'a')))
            # print('a is directory:', os.path.isdir(os.path.join(work, 'a')))

            # # Now create its target as a directory symlink.
            # os.symlink(
                # '../y',
                # os.path.join(work, 'x', 'b'),
                # target_is_directory=True
            # )

            # print('a is directory after retarget:', os.path.isdir(
                # os.path.join(work, 'a')
            # ))

            # with open(os.path.join(work, 'a', 'data.txt'), 'wb') as fp:
                # fp.write(b'DATA')

            # print('file exists:', os.path.exists(
                # os.path.join(work, 'y', 'data.txt')
            # ))
        # finally:
            # shutil.rmtree(work)

    @unittest.skipIf(os.name == 'nt', 'POSIX symlink behaviour is needed')
    def test_unarchive_symlink_retargeted_inside(self):
        # A later link that changes an earlier one, but keeps everything
        # inside the destination, is still accepted.
        work = tempfile.mkdtemp()
        try:
            arc = os.path.join(work, 'inside.tar')
            members = []
            for name in ('x', 'y'):
                d = tarfile.TarInfo(name)
                d.type = tarfile.DIRTYPE
                d.mode = 0o755
                members.append((d, None))
            a = tarfile.TarInfo('a')
            a.type = tarfile.SYMTYPE
            a.linkname = 'x/b'
            b = tarfile.TarInfo('x/b')
            b.type = tarfile.SYMTYPE
            b.linkname = '../y'
            f = tarfile.TarInfo('a/data.txt')
            f.size = 4
            members.extend([(a, None), (b, None), (f, b'DATA')])
            self._make_tar(arc, members)
            dest = os.path.join(work, 'dest')
            os.mkdir(dest)
            unarchive(arc, dest, check=True)
            with open(os.path.join(dest, 'y', 'data.txt'), 'rb') as fp:
                self.assertEqual(fp.read(), b'DATA')
        finally:
            shutil.rmtree(work)

    def test_string_sequence(self):
        self.assertTrue(is_string_sequence(['a']))
        self.assertTrue(is_string_sequence(['a', 'b']))
        self.assertFalse(is_string_sequence(['a', 'b', None]))
        self.assertRaises(AssertionError, is_string_sequence, [])

    @unittest.skipIf('SKIP_ONLINE' in os.environ, 'Skipping online test')
    @unittest.skipIf('SKIP_EXT_PACKAGE_DATA' in os.environ, 'Skipping test requiring external package data')
    @unittest.skipUnless(ssl, 'SSL required for this test.')
    def test_package_data(self):
        data = get_package_data(name='config', version='0.3.6')
        self.assertTrue(data)
        self.assertTrue('index-metadata' in data)
        metadata = data['index-metadata']
        self.assertEqual(metadata['name'], 'config')
        self.assertEqual(metadata['version'], '0.3.6')
        data = get_package_data(name='config', version='0.3.5')
        self.assertFalse(data)

    @unittest.skipIf(os.name != 'posix', 'Test is only valid for POSIX')
    def test_pypirc_mode(self):
        workdir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, workdir)
        fn = os.path.join(workdir, '.pypirc')
        self.addCleanup(os.umask, os.umask(0o022))

        def mode():
            return os.stat(fn).st_mode & 0o777

        # A new file is private, whatever the umask allows
        PyPIRCFile(fn).update('fred', 'a-long-first-password')
        self.assertEqual(mode(), 0o600)
        # Rewriting replaces the whole content
        PyPIRCFile(fn).update('fred', 'short')
        with open(fn) as f:
            data = f.read()
        self.assertIn('short', data)
        self.assertNotIn('first', data)
        # A mode chosen by the user is kept
        os.chmod(fn, 0o640)
        PyPIRCFile(fn).update('fred', 'other')
        self.assertEqual(mode(), 0o640)

    def test_zip_dir(self):
        d = os.path.join(HERE, 'foofoo')
        data = zip_dir(d)
        self.assertIsInstance(data, BytesIO)

    def test_configurator(self):
        d = {
            'a': 1,
            'b': 2.0,
            'c': 'xyz',
            'd': 'inc://' + os.path.join(HERE, 'included.json'),
            'e': 'inc://' + 'included.json',
            'stderr': 'ext://sys.stderr',
            'list_o_stuff': [
                'cfg://stderr',
                'ext://sys.stdout',
                'ext://logging.NOTSET',
            ],
            'dict_o_stuff': {
                'k1': 'cfg://list_o_stuff[1]',
                'k2': 'abc',
                'k3': 'cfg://list_o_stuff',
            },
            'another_dict_o_stuff': {
                'k1': 'cfg://dict_o_stuff[k2]',
                'k2': 'ext://re.I',
                'k3': 'cfg://dict_o_stuff[k3][0]',
            },
            'custom': {
                '()': __name__ + '.TestContainer',
                '[]': [1, 'a', 2.0, ('b', 'c', 'd')],
                '.': {
                    'p1': 'a',
                    'p2': 'b',
                    'p3': {
                        '()': __name__ + '.TestContainer',
                        '[]': [1, 2],
                        '.': {
                            'p1': 'c',
                        },
                    },
                },
                'k1': 'v1',
                'k2': 'v2',
            }
        }

        cfg = Configurator(d, HERE)
        self.assertEqual(cfg['a'], 1)
        self.assertEqual(cfg['b'], 2.0)
        self.assertEqual(cfg['c'], 'xyz')
        self.assertIs(cfg['stderr'], sys.stderr)
        self.assertIs(cfg['list_o_stuff'][0], sys.stderr)
        self.assertIs(cfg['list_o_stuff'][1], sys.stdout)
        self.assertIs(cfg['list_o_stuff'][-1], 0)  # logging.NOTSET == 0
        self.assertIs(cfg['dict_o_stuff']['k1'], sys.stdout)
        self.assertIs(cfg['another_dict_o_stuff']['k1'], 'abc')
        self.assertIs(cfg['another_dict_o_stuff']['k2'], re.I)
        self.assertIs(cfg['another_dict_o_stuff']['k3'], sys.stderr)
        custom = cfg['custom']
        self.assertIsInstance(custom, TestContainer)
        self.assertEqual(custom.args, (1, 'a', 2.0, ('b', 'c', 'd')))
        self.assertEqual(custom.kwargs, {'k1': 'v1', 'k2': 'v2'})
        self.assertEqual(custom.p1, 'a')
        self.assertEqual(custom.p2, 'b')
        self.assertIsInstance(custom.p3, TestContainer)
        self.assertEqual(custom.p3.args, (1, 2))
        self.assertEqual(custom.p3.kwargs, {})
        self.assertEqual(custom.p3.p1, 'c')
        self.assertEqual(cfg['d'], {'foo': 'bar', 'bar': 'baz'})
        self.assertEqual(cfg['e'], {'foo': 'bar', 'bar': 'baz'})

    def test_pypirc(self):
        # The example from docs/tutorial.rst: two index-servers, each with its
        # own credentials; a server is identified by its repository URL.
        content = textwrap.dedent("""\
            [distutils]
            index-servers =
                pypi
                test

            [pypi]
            username: me
            password: my_strong_password

            [test]
            repository: http://localhost:8080/
            username: test
            password: secret
            """)
        fd, fn = tempfile.mkstemp()
        os.close(fd)
        self.addCleanup(os.remove, fn)
        pypi = {
            'server': 'pypi',
            'username': 'me',
            'password': 'my_strong_password',
            'repository': PyPIRCFile.DEFAULT_REPOSITORY,
            'realm': 'pypi',
        }
        test = {
            'server': 'test',
            'username': 'test',
            'password': 'secret',
            'repository': 'http://localhost:8080/',
            'realm': 'pypi',
        }
        for order in (('pypi', 'test'), ('test', 'pypi')):
            listed = ''.join('    %s\n' % s for s in order)
            with open(fn, 'w') as f:
                f.write(content.replace('    pypi\n    test\n', listed, 1))
            self.assertEqual(PyPIRCFile(fn, url=PyPIRCFile.DEFAULT_REPOSITORY).read(), pypi)
            self.assertEqual(PyPIRCFile(fn, url=test['repository']).read(), test)


def _speed_range(min_speed, max_speed):
    return tuple(['%d KB/s' % v for v in range(min_speed, max_speed + 1)])


def _eta_range(min_eta, max_eta, prefix='ETA '):
    msg = prefix + ': 00:00:%02d'
    return tuple([msg % v for v in range(min_eta, max_eta + 1)])


class ProgressTestCase(DistlibTestCase):

    def test_stop_with_unknown_maximum(self):
        now = 0
        self.addCleanup(setattr, time, 'time', time.time)
        time.time = lambda: now
        bar = Progress(maxval=None).start()
        now = 2
        bar.increment(100)
        now = 5
        bar.stop()
        self.assertEqual(bar.cur, 100)
        self.assertEqual(bar.ETA, 'Done: 00:00:05')
        self.assertEqual(bar.speed, '20 B/s')
        now = 8
        bar.stop()
        self.assertEqual(bar.elapsed, 5)

    def test_empty_progress_range_is_complete(self):
        for value in (0, 10):
            bar = Progress(minval=value, maxval=value).start()
            self.assertEqual(bar.percentage, '100 %')
            bar.stop()
            self.assertEqual(bar.percentage, '100 %')

    def test_stopped_empty_progress_range_reports_elapsed(self):
        now = 0
        self.addCleanup(setattr, time, 'time', time.time)
        time.time = lambda: now
        bar = Progress(minval=10, maxval=10).start()
        now = 2
        bar.stop()
        self.assertEqual(bar.percentage, '100 %')
        self.assertEqual(bar.ETA, 'Done: 00:00:02')

    def test_stopped_unknown_maximum_without_elapsed_shows_zero(self):
        bar = Progress(maxval=None).start()
        bar.stop()
        self.assertEqual(bar.ETA, 'Done: 00:00:00')

    # Of late, the speed tests keep failing on Windows
    @unittest.skipIf(IN_GITHUB_WORKFLOW, 'Test disabled on some environments due to performance')
    def test_basic(self):

        # These ranges may need tweaking to cater for especially slow
        # machines
        if os.name == 'nt':
            speed1 = _speed_range(18, 20)
            speed2 = _speed_range(20, 22)
        else:
            speed1 = _speed_range(16, 19)
            speed2 = _speed_range(20, 22)
        expected = (
            (' 10 %', _eta_range(4, 7), speed1),
            (' 20 %', _eta_range(4, 7), speed1),
            (' 30 %', _eta_range(3, 4), speed1),
            (' 40 %', _eta_range(3, 3), speed1),
            (' 50 %', _eta_range(2, 2), speed1),
            (' 60 %', _eta_range(2, 2), speed1),
            (' 70 %', _eta_range(1, 1), speed1),
            (' 80 %', _eta_range(1, 1), speed1),
            (' 90 %', _eta_range(0, 0), speed1),
            ('100 %', _eta_range(4, 5, 'Done'), speed2),
        )
        bar = Progress(maxval=100000).start()
        for i, v in enumerate(range(10000, 100000, 10000)):
            time.sleep(0.5)
            bar.update(v)
            p, e, s = expected[i]
            self.assertEqual(bar.percentage, p)
            self.assertIn(bar.ETA, e, p)
            self.assertIn(bar.speed, s)
        bar.stop()
        p, e, s = expected[i + 1]
        self.assertEqual(bar.percentage, p)
        self.assertIn(bar.ETA, e, p)
        self.assertIn(bar.speed, s)

    # Of late, the speed tests keep failing on Windows
    @unittest.skipIf(IN_GITHUB_WORKFLOW, 'Test disabled on some environments due to performance')
    def test_unknown(self):
        if os.name == 'nt':
            speed = _speed_range(17, 20)
        else:
            speed = _speed_range(17, 19)
        expected = (
            (' ?? %', 'ETA : ??:??:??', speed),
            (' ?? %', 'ETA : ??:??:??', speed),
            (' ?? %', 'ETA : ??:??:??', speed),
            (' ?? %', 'ETA : ??:??:??', speed),
            (' ?? %', 'ETA : ??:??:??', speed),
            (' ?? %', 'ETA : ??:??:??', speed),
            (' ?? %', 'ETA : ??:??:??', speed),
            (' ?? %', 'ETA : ??:??:??', speed),
            (' ?? %', 'ETA : ??:??:??', speed),
            ('100 %', 'Done: 00:00:04', speed),
        )
        bar = Progress(maxval=None).start()
        for i, v in enumerate(range(10000, 100000, 10000)):
            time.sleep(0.5)
            bar.update(v)
            p, e, s = expected[i]
            self.assertEqual(bar.percentage, p)
            self.assertEqual(bar.ETA, e)
            self.assertIn(bar.speed, s)
        bar.stop()
        p, e, s = expected[i + 1]
        self.assertEqual(bar.percentage, p)
        self.assertEqual(bar.ETA, e)
        self.assertIn(bar.speed, s)


class FileOpsTestCase(DistlibTestCase):

    def setUp(self):
        self.fileop = FileOperator()
        self.workdir = tempfile.mkdtemp()

    def tearDown(self):
        if os.path.isdir(self.workdir):
            shutil.rmtree(self.workdir)

    def test_ensure_dir(self):
        td = self.workdir
        os.rmdir(td)
        self.fileop.ensure_dir(td)
        self.assertTrue(os.path.exists(td))
        self.fileop.dry_run = True
        os.rmdir(td)
        self.fileop.ensure_dir(td)
        self.assertFalse(os.path.exists(td))

    def test_ensure_removed(self):
        td = self.workdir
        self.assertTrue(os.path.exists(td))
        self.fileop.dry_run = True
        self.fileop.ensure_removed(td)
        self.assertTrue(os.path.exists(td))
        self.fileop.dry_run = False
        self.fileop.ensure_removed(td)
        self.assertFalse(os.path.exists(td))

    @unittest.skipIf(os.name != 'posix', 'Test requires symbolic links')
    def test_ensure_removed_dangling_symlink(self):
        path = os.path.join(self.workdir, 'link')
        os.symlink(os.path.join(self.workdir, 'missing'), path)
        self.fileop.dry_run = True
        self.fileop.ensure_removed(path)
        self.assertTrue(os.path.lexists(path))

        self.fileop.dry_run = False
        self.fileop.record = True
        self.fileop.record_as_written(path)
        self.fileop.ensure_removed(path)
        self.assertFalse(os.path.lexists(path))
        self.assertNotIn(path, self.fileop.files_written)
        self.fileop.ensure_removed(path)

    @unittest.skipIf(os.name != 'posix', 'Test requires symbolic links')
    def test_ensure_removed_directory_symlink(self):
        target = os.path.join(self.workdir, 'target')
        os.mkdir(target)
        marker = os.path.join(target, 'keep.txt')
        self.fileop.write_text_file(marker, 'keep', 'utf-8')
        path = os.path.join(self.workdir, 'link')
        os.symlink(target, path)
        self.fileop.ensure_removed(path)
        self.assertFalse(os.path.lexists(path))
        self.assertTrue(os.path.isfile(marker))

    @unittest.skipIf(os.name != 'posix', 'Test requires symbolic links')
    def test_write_binary_file_dangling_symlink(self):
        path = os.path.join(self.workdir, 'link')
        target = os.path.join(self.workdir, 'missing')
        os.symlink(target, path)
        self.fileop.write_binary_file(path, b'data')
        self.assertFalse(os.path.islink(path))
        self.assertTrue(os.path.isfile(path))
        with open(path, 'rb') as f:
            self.assertEqual(f.read(), b'data')
        self.assertFalse(os.path.lexists(target))

    def test_is_writable(self):
        sd = 'subdir'
        ssd = 'subsubdir'
        path = os.path.join(self.workdir, sd, ssd)
        os.makedirs(path)
        path = os.path.join(path, 'test')
        self.assertTrue(self.fileop.is_writable(path))
        if os.name == 'posix':
            self.assertFalse(self.fileop.is_writable('/etc'))

    def test_byte_compile(self):
        path = os.path.join(self.workdir, 'hello.py')
        if sys.version_info[:2] >= (3, 15):
            dpath = cache_from_source(path, optimization='')
        else:
            dpath = cache_from_source(path, True)
        self.fileop.write_text_file(path, 'print("Hello, world!")', 'utf-8')
        self.fileop.byte_compile(path, optimize=False)
        self.assertTrue(os.path.exists(dpath))

    def test_byte_compile_current_cache(self):
        path = os.path.join(self.workdir, 'hello.py')
        self.fileop.write_text_file(path, 'value = 1', 'utf-8')
        dpath = self.fileop.byte_compile(path)
        os.utime(path, (1, 1))
        os.utime(dpath, (2, 2))
        with open(dpath, 'rb') as stream:
            original = stream.read()

        self.fileop.record = True
        self.assertEqual(self.fileop.byte_compile(path), dpath)
        self.assertEqual(os.stat(dpath).st_mtime, 2)
        self.assertIn(dpath, self.fileop.files_written)
        with open(dpath, 'rb') as stream:
            self.assertEqual(stream.read(), original)

        self.fileop.write_text_file(path, 'value = 2', 'utf-8')
        os.utime(path, (1, 1))
        self.fileop.byte_compile(path, force=True)
        with open(dpath, 'rb') as stream:
            self.assertNotEqual(stream.read(), original)

    @unittest.skipIf(sys.version_info[0] < 3, 'Explicit optimization requires Python 3')
    def test_byte_compile_optimization(self):
        from importlib.machinery import SourcelessFileLoader

        path = os.path.join(self.workdir, 'hello.py')
        self.fileop.write_text_file(path, 'print(__debug__)', 'utf-8')
        for optimize in (False, True):
            dpath = self.fileop.byte_compile(path, optimize=optimize, prefix=self.workdir + os.sep)
            code = SourcelessFileLoader('hello', dpath).get_code('hello')
            self.assertEqual(code.co_filename, 'hello.py')
            # Run the generated code separately so coverage does not try to
            # report on its deliberately relative diagnostic filename.
            output = subprocess.check_output([sys.executable, dpath])
            self.assertEqual(output.strip(), str(not optimize).encode('ascii'))

    def test_byte_compile_dry_run(self):
        path = os.path.join(self.workdir, 'missing.py')
        self.fileop.dry_run = True
        self.fileop.record = True
        dpath = self.fileop.byte_compile(path)
        self.assertFalse(os.path.exists(dpath))
        self.assertIn(dpath, self.fileop.files_written)

    @unittest.skipIf(sys.version_info[:2] < (3, 7), 'Hash invalidation requires Python 3.7')
    def test_byte_compile_hashed_invalidation(self):
        import py_compile

        path = os.path.join(self.workdir, 'hello.py')
        self.fileop.write_text_file(path, 'value = 1', 'utf-8')
        for mode, flags in ((True, 3), (py_compile.PycInvalidationMode.UNCHECKED_HASH, 1)):
            dpath = self.fileop.byte_compile(path, force=True, hashed_invalidation=mode)
            with open(dpath, 'rb') as stream:
                self.assertEqual(int.from_bytes(stream.read(8)[4:], 'little'), flags)

    def write_some_files(self):
        path = os.path.join(self.workdir, 'file1')
        written = []
        self.fileop.write_text_file(path, 'test', 'utf-8')
        written.append(path)
        path = os.path.join(self.workdir, 'file2')
        self.fileop.copy_file(written[0], path)
        written.append(path)
        path = os.path.join(self.workdir, 'dir1')
        self.fileop.ensure_dir(path)
        return set(written), set([path])

    def test_copy_check(self):
        srcpath = os.path.join(self.workdir, 'file1')
        self.fileop.write_text_file(srcpath, 'test', 'utf-8')
        dstpath = os.path.join(self.workdir, 'file2')
        os.mkdir(dstpath)
        self.assertRaises(ValueError, self.fileop.copy_file, srcpath, dstpath)
        os.rmdir(dstpath)
        if os.name == 'posix':  # symlinks available
            linkpath = os.path.join(self.workdir, 'file3')
            self.fileop.write_text_file(linkpath, 'linkdest', 'utf-8')
            os.symlink(linkpath, dstpath)
            self.assertRaises(ValueError, self.fileop.copy_file, srcpath, dstpath)

    def test_commit(self):
        # will assert if record isn't set
        self.assertRaises(AssertionError, self.fileop.commit)
        self.fileop.record = True
        expected = self.write_some_files()
        actual = self.fileop.commit()
        self.assertEqual(actual, expected)
        self.assertFalse(self.fileop.record)

    def test_rollback(self):
        # will assert if record isn't set
        self.assertRaises(AssertionError, self.fileop.commit)
        self.fileop.record = True
        self.write_some_files()
        self.fileop.rollback()
        self.assertEqual(os.listdir(self.workdir), [])
        self.assertFalse(self.fileop.record)


class GlobTestCaseBase(TempdirManager, DistlibTestCase):

    def build_files_tree(self, files):
        tempdir = self.mkdtemp()
        for filepath in files:
            is_dir = filepath.endswith('/')
            filepath = os.path.join(tempdir, *filepath.split('/'))
            if is_dir:
                dirname = filepath
            else:
                dirname = os.path.dirname(filepath)
            if dirname and not os.path.exists(dirname):
                os.makedirs(dirname)
            if not is_dir:
                self.write_file(filepath, 'babar')
        return tempdir

    @staticmethod
    def os_dependent_path(path):
        path = path.rstrip('/').split('/')
        return os.path.join(*path)

    def clean_tree(self, spec):
        files = []
        for path, includes in spec.items():
            if includes:
                files.append(self.os_dependent_path(path))
        return sorted(files)


class GlobTestCase(GlobTestCaseBase):

    def assertGlobMatch(self, glob, spec):
        tempdir = self.build_files_tree(spec)
        expected = self.clean_tree(spec)
        os.chdir(tempdir)
        result = sorted(iglob(glob))
        self.assertEqual(expected, result)

    def test_regex_rich_glob(self):
        matches = RICH_GLOB.findall(r"babar aime les {fraises} est les {huitres}")
        self.assertEqual(["fraises", "huitres"], matches)

    def test_simple_glob(self):
        glob = '*.tp?'
        spec = {'coucou.tpl': True, 'coucou.tpj': True, 'Donotwant': False}
        self.assertGlobMatch(glob, spec)

    def test_simple_glob_in_dir(self):
        glob = os.path.join('babar', '*.tp?')
        spec = {'babar/coucou.tpl': True, 'babar/coucou.tpj': True, 'babar/toto.bin': False, 'Donotwant': False}
        self.assertGlobMatch(glob, spec)

    def test_recursive_glob_head(self):
        glob = os.path.join('**', 'tip', '*.t?l')
        spec = {
            'babar/zaza/zuzu/tip/coucou.tpl': True,
            'babar/z/tip/coucou.tpl': True,
            'babar/tip/coucou.tpl': True,
            'babar/zeop/tip/babar/babar.tpl': False,
            'babar/z/tip/coucou.bin': False,
            'babar/toto.bin': False,
            'zozo/zuzu/tip/babar.tpl': True,
            'zozo/tip/babar.tpl': True,
            'Donotwant': False
        }
        self.assertGlobMatch(glob, spec)

    def test_recursive_glob_tail(self):
        glob = os.path.join('babar', '**')
        spec = {
            'babar/zaza/': True,
            'babar/zaza/zuzu/': True,
            'babar/zaza/zuzu/babar.xml': True,
            'babar/zaza/zuzu/toto.xml': True,
            'babar/zaza/zuzu/toto.csv': True,
            'babar/zaza/coucou.tpl': True,
            'babar/bubu.tpl': True,
            'zozo/zuzu/tip/babar.tpl': False,
            'zozo/tip/babar.tpl': False,
            'Donotwant': False
        }
        self.assertGlobMatch(glob, spec)

    def test_recursive_glob_middle(self):
        glob = os.path.join('babar', '**', 'tip', '*.t?l')
        spec = {
            'babar/zaza/zuzu/tip/coucou.tpl': True,
            'babar/z/tip/coucou.tpl': True,
            'babar/tip/coucou.tpl': True,
            'babar/zeop/tip/babar/babar.tpl': False,
            'babar/z/tip/coucou.bin': False,
            'babar/toto.bin': False,
            'zozo/zuzu/tip/babar.tpl': False,
            'zozo/tip/babar.tpl': False,
            'Donotwant': False
        }
        self.assertGlobMatch(glob, spec)

    def test_recursive_glob_after_wildcard(self):
        for glob in (os.path.join('b?bar', '**', 'tip', '*.t?l'), os.path.join('{babar,zozo}', '**', 'tip', '*.t?l'),
                     os.path.join('[b]abar', '**', 'tip', '*.t?l')):
            spec = {
                'babar/zaza/zuzu/tip/coucou.tpl': True,
                'babar/tip/coucou.tpl': True,
                'babar/z/tip/coucou.bin': False,
                'zozo/tip/babar.tpl': glob.startswith('{'),
                'Donotwant': False
            }
            self.assertGlobMatch(glob, spec)

        glob = os.path.join('*', '**')
        spec = {
            'babar/zaza/': True,
            'babar/zaza/zuzu/': True,
            'babar/zaza/zuzu/toto.xml': True,
            'babar/bubu.tpl': True,
            'zozo/tip/': True,
            'zozo/tip/babar.tpl': True
        }
        self.assertGlobMatch(glob, spec)

    def test_glob_set_tail(self):
        glob = os.path.join('bin', '*.{bin,sh,exe}')
        spec = {
            'bin/babar.bin': True,
            'bin/zephir.sh': True,
            'bin/celestine.exe': True,
            'bin/cornelius.bat': False,
            'bin/cornelius.xml': False,
            'toto/yurg': False,
            'Donotwant': False
        }
        self.assertGlobMatch(glob, spec)

    def test_glob_set_middle(self):
        glob = os.path.join('xml', '{babar,toto}.xml')
        spec = {
            'xml/babar.xml': True,
            'xml/toto.xml': True,
            'xml/babar.xslt': False,
            'xml/cornelius.sgml': False,
            'xml/zephir.xml': False,
            'toto/yurg.xml': False,
            'Donotwant': False
        }
        self.assertGlobMatch(glob, spec)

    def test_glob_set_head(self):
        glob = os.path.join('{xml,xslt}', 'babar.*')
        spec = {
            'xml/babar.xml': True,
            'xml/toto.xml': False,
            'xslt/babar.xslt': True,
            'xslt/toto.xslt': False,
            'toto/yurg.xml': False,
            'Donotwant': False
        }
        self.assertGlobMatch(glob, spec)

    def test_glob_all(self):
        dirs = '{%s,%s}' % (os.path.join('xml', '*'), os.path.join('xslt', '**'))
        glob = os.path.join(dirs, 'babar.xml')
        spec = {
            'xml/a/babar.xml': True,
            'xml/b/babar.xml': True,
            'xml/a/c/babar.xml': False,
            'xslt/a/babar.xml': True,
            'xslt/b/babar.xml': True,
            'xslt/a/c/babar.xml': True,
            'toto/yurg.xml': False,
            'Donotwant': False
        }
        self.assertGlobMatch(glob, spec)

    def test_invalid_glob_pattern(self):
        invalids = [
            'ppooa**',
            'azzaeaz4**/',
            '/**ddsfs',
            '**##1e"&e',
            'DSFb**c009',
            '{',
            '{aaQSDFa',
            '}',
            'aQSDFSaa}',
            '{**a,',
            ',**a}',
            '{a**,',
            ',b**}',
            '{a**a,babar}',
            '{bob,b**z}',
        ]
        for pattern in invalids:
            self.assertRaises(ValueError, iglob, pattern)

    def test_parse_requirement(self):
        # Empty requirements
        for empty in ('', '#this should be ignored'):
            self.assertIsNone(parse_requirement(empty))

        # Invalid requirements
        for invalid in ('a (', 'a/', 'a$', 'a [', 'a () [],', 'a 1.2', 'a [ ab cd ]',
                        'a ( )', 'a ( >= 1 < 2 )'):
            self.assertRaises(SyntaxError, parse_requirement, invalid)

        # Valid requirements
        def validate(r, values):
            self.assertEqual(r.name, values[0])
            self.assertEqual(r.constraints, values[1])
            self.assertEqual(r.extras, values[2])
            self.assertEqual(r.requirement, values[3])
            self.assertEqual(r.url, values[4])

        r = parse_requirement('a')
        validate(r, ('a', None, None, 'a', None))
        r = parse_requirement('a >= 1.2, <2.0,!=1.7')
        validate(r, ('a', [('>=', '1.2'), ('<', '2.0'), ('!=', '1.7')], None, 'a >= 1.2, < 2.0, != 1.7', None))
        r = parse_requirement('a [ab,cd , ef] >= 1.2, <2.0')
        validate(r, ('a', [('>=', '1.2'), ('<', '2.0')], ['ab', 'cd', 'ef'], 'a >= 1.2, < 2.0', None))
        r = parse_requirement('a[]')
        validate(r, ('a', None, None, 'a', None))
        r = parse_requirement('a (== 1.2.*, != 1.2.1.*)')
        validate(r, ('a', [('==', '1.2.*'), ('!=', '1.2.1.*')], None, 'a == 1.2.*, != 1.2.1.*', None))
        r = parse_requirement('a [ ab, cd ] (\t>= 1.2, < 2.0\t)')
        validate(r, ('a', [('>=', '1.2'), ('<', '2.0')], ['ab', 'cd'], 'a >= 1.2, < 2.0', None))
        r = parse_requirement('a [\t ]')
        validate(r, ('a', None, None, 'a', None))
        r = parse_requirement('a ( 1.2 )')
        validate(r, ('a', [('~=', '1.2')], None, 'a ~= 1.2', None))
        r = parse_requirement(u'a ( == 1.0+\u0661 )')
        self.assertEqual(r.constraints, [('==', u'1.0+\u0661')])
        r = parse_requirement('a @ http://domain.com/path#abc=def')
        validate(r, ('a', None, None, 'a', 'http://domain.com/path#abc=def'))
        r = parse_requirement('a @ file:///path/to/a.tar.gz')
        validate(r, ('a', None, None, 'a', 'file:///path/to/a.tar.gz'))
        # See issue #148
        r = parse_requirement('a >=3.6')
        validate(r, ('a', [('>=', '3.6')], None, 'a >= 3.6', None))
        r = parse_requirement('a >=3.6,')
        validate(r, ('a', [('>=', '3.6')], None, 'a >= 3.6', None))

        if False:  # TODO re-enable
            for e in ('*', ':*:', ':meta:', '-', '-abc'):
                r = parse_requirement('a [%s]' % e)
                validate(r, ('a', None, [e], 'a', None))

    def test_parse_requirement_invalid_url(self):
        self.assertRaises(SyntaxError, parse_requirement, 'demo @ https://[::1/pkg.zip')

    def test_deeply_nested_marker_parentheses(self):
        marker = '(' * 500
        self.assertRaises(SyntaxError, parse_marker, marker)
        self.assertRaises(SyntaxError, parse_requirement, 'demo; ' + marker)

    def test_parse_epoch_requirement(self):
        cases = (
            ('a == 1!1.0', [('==', '1!1.0')]),
            ('a (== 1!1.0)', [('==', '1!1.0')]),
            ('a >= 1!1.0, < 2!1.0', [('>=', '1!1.0'), ('<', '2!1.0')]),
            ('a (>= 1!1.0, < 2!1.0)', [('>=', '1!1.0'), ('<', '2!1.0')]),
            ('a (1!1.0)', [('~=', '1!1.0')]),
        )
        for requirement, constraints in cases:
            self.assertEqual(parse_requirement(requirement).constraints, constraints)

    def test_write_exports(self):
        exports = {
            'foo': {
                'v1': ExportEntry('v1', 'p1', 's1', []),
                'v2': ExportEntry('v2', 'p2', 's2', ['f2=a', 'g2']),
            },
            'bar': {
                'v3': ExportEntry('v3', 'p3', 's3', ['f3', 'g3=h']),
                'v4': ExportEntry('v4', 'p4', 's4', ['f4', 'g4']),
            },
        }

        fd, fn = tempfile.mkstemp()
        try:
            os.close(fd)
            with open(fn, 'wb') as f:
                write_exports(exports, f)
            with open(fn, 'rb') as f:
                actual = read_exports(f)
            self.assertEqual(actual, exports)
        finally:
            os.remove(fn)

    def test_exports_name_case(self):
        stream = io.BytesIO(b'[console_scripts]\nFooBar = a:b\n')
        exports = read_exports(stream)
        self.assertEqual(list(exports['console_scripts']), ['FooBar'])
        self.assertEqual(exports['console_scripts']['FooBar'].name, 'FooBar')

        stream = io.BytesIO()
        write_exports(exports, stream)
        self.assertIn(b'FooBar = a:b', stream.getvalue())

    def test_get_extras(self):
        cases = (
            (['*'], ['i18n'], set(['i18n'])),
            (['*', '-bar'], ['foo', 'bar'], set(['foo'])),
        )
        for requested, available, expected in cases:
            actual = get_extras(requested, available)
            self.assertEqual(actual, expected)



HERE = os.path.dirname(os.path.abspath(__file__))


@unittest.skipIf(ssl is None, 'SSL not available')
class HTTPSTunnelTestCase(DistlibTestCase):
    """
    Requests made through an HTTP proxy are tunnelled with CONNECT, so the
    certificate must be checked against the target host, not the proxy.
    """

    def start_proxy(self):
        # A CONNECT proxy which terminates TLS itself, using a certificate for
        # its own name (localhost) whatever host the client asked for.
        import socket
        import threading

        certfile = os.path.join(HERE, 'keycert.pem')
        context = ssl.SSLContext(ssl.PROTOCOL_SSLv23)
        context.load_cert_chain(certfile)
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(('127.0.0.1', 0))
        listener.listen(5)
        self.addCleanup(listener.close)
        port = listener.getsockname()[1]

        def handle(conn):
            try:
                data = b''
                while b'\r\n\r\n' not in data:
                    chunk = conn.recv(4096)
                    if not chunk:
                        return
                    data += chunk
                conn.sendall(b'HTTP/1.0 200 Connection established\r\n\r\n')
                conn = context.wrap_socket(conn, server_side=True)
                data = b''
                while b'\r\n\r\n' not in data:
                    chunk = conn.recv(4096)
                    if not chunk:
                        return
                    data += chunk
                body = b'from the proxy'
                conn.sendall(b'HTTP/1.0 200 OK\r\nContent-Length: ' + str(len(body)).encode('ascii') +
                             b'\r\nConnection: close\r\n\r\n' + body)
            except Exception:
                pass
            finally:
                conn.close()

        def serve():
            while True:
                try:
                    conn, _ = listener.accept()
                except Exception:
                    return
                t = threading.Thread(target=handle, args=(conn,))
                t.daemon = True
                t.start()

        t = threading.Thread(target=serve)
        t.daemon = True
        t.start()
        return port

    def open_via_proxy(self, url):
        from distlib.compat import build_opener
        from distlib.util import HTTPSHandler
        try:
            from urllib.request import ProxyHandler
        except ImportError:  # pragma: no cover
            from urllib2 import ProxyHandler

        port = self.start_proxy()
        saved = {}
        for k in ('no_proxy', 'NO_PROXY'):
            if k in os.environ:
                saved[k] = os.environ.pop(k)
        self.addCleanup(os.environ.update, saved)
        # The proxy's own name matches its certificate.
        proxy = ProxyHandler({'https': 'http://localhost:%d' % port})
        opener = build_opener(proxy, HTTPSHandler(os.path.join(HERE, 'keycert.pem')))
        return opener.open(url, timeout=10)

    def test_proxy_cannot_impersonate_target(self):
        from distlib.compat import CertificateError, URLError
        self.assertRaises((CertificateError, URLError, ssl.SSLError), self.open_via_proxy,
                          'https://distlib-target.invalid/')

    def test_tunnel_to_matching_host(self):
        response = self.open_via_proxy('https://localhost/')
        try:
            self.assertEqual(response.read(), b'from the proxy')
        finally:
            response.close()


@unittest.skipIf(ssl is None, 'SSL not available')
class HTTPSHostNameTestCase(DistlibTestCase):
    """
    The ssl module checks the host name against the server's certificate, as
    part of the handshake.
    """

    # keycert.pem is for the name localhost. The other two are for the address
    # 127.0.0.1, which keycert_ip.pem has as an iPAddress and
    # keycert_ip_as_dns.pem has, as text, as a dNSName.

    def start_server(self, certname):
        import socket
        import threading

        context = ssl.SSLContext(ssl.PROTOCOL_SSLv23)
        context.load_cert_chain(os.path.join(HERE, certname))
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(('127.0.0.1', 0))
        listener.listen(5)
        self.addCleanup(listener.close)

        def serve():
            while True:
                try:
                    conn, _ = listener.accept()
                except Exception:
                    return
                try:
                    conn.settimeout(10)
                    conn = context.wrap_socket(conn, server_side=True)
                    data = b''
                    while b'\r\n\r\n' not in data:
                        chunk = conn.recv(4096)
                        if not chunk:
                            break
                        data += chunk
                    else:
                        conn.sendall(b'HTTP/1.0 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nOK')
                except Exception:
                    pass
                finally:
                    conn.close()

        t = threading.Thread(target=serve)
        t.daemon = True
        t.start()
        return listener.getsockname()[1]

    def fetch(self, host, certname, check_domain=True):
        from distlib.compat import build_opener
        from distlib.util import HTTPSHandler
        try:
            from urllib.request import ProxyHandler
        except ImportError:  # pragma: no cover
            from urllib2 import ProxyHandler

        port = self.start_server(certname)
        handler = HTTPSHandler(os.path.join(HERE, certname), check_domain)
        response = build_opener(ProxyHandler({}), handler).open('https://%s:%d/' % (host, port), timeout=10)
        try:
            return response.read()
        finally:
            response.close()

    def assertMismatch(self, host, certname):
        from distlib.compat import CertificateError, URLError
        self.assertRaises((CertificateError, URLError, ssl.SSLError), self.fetch, host, certname)
        # It's the host name which is refused, not the certificate.
        self.assertEqual(self.fetch(host, certname, check_domain=False), b'OK')

    def test_context_checks_host_name(self):
        from distlib.util import HTTPSConnection

        port = self.start_server('keycert.pem')
        for check_domain in (True, False):
            conn = HTTPSConnection('localhost', port, timeout=10)
            conn.ca_certs = os.path.join(HERE, 'keycert.pem')
            conn.check_domain = check_domain
            conn.connect()
            try:
                self.assertEqual(conn.sock.context.check_hostname, check_domain)
            finally:
                conn.close()

    def test_matching_name(self):
        self.assertEqual(self.fetch('localhost', 'keycert.pem'), b'OK')

    def test_name_does_not_match_address(self):
        self.assertMismatch('127.0.0.1', 'keycert.pem')

    @unittest.skipIf(sys.version_info[0] < 3, 'Python 2 does not match IP addresses')
    def test_matching_address(self):
        self.assertEqual(self.fetch('127.0.0.1', 'keycert_ip.pem'), b'OK')

    @unittest.skipIf(sys.version_info[0] < 3, 'Python 2 does not match IP addresses')
    def test_address_is_not_matched_as_name(self):
        self.assertMismatch('127.0.0.1', 'keycert_ip_as_dns.pem')


if __name__ == '__main__':  # pragma: no cover
    unittest.main()
