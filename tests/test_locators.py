# -*- coding: utf-8 -*-
#
# Copyright (C) 2012-2026 Vinay Sajip.
# Licensed to the Python Software Foundation under a contributor agreement.
# See LICENSE.txt and CONTRIBUTORS.txt.
#
from __future__ import unicode_literals
import gzip
import io
import os
import posixpath
try:
    import ssl
except ImportError:
    ssl = None
import sys
import zlib

from compat import unittest
from support import DistlibTestCase

from distlib import DistlibException
from distlib.compat import url2pathname, urlparse
from distlib.database import (Distribution, DistributionPath, make_graph, make_dist)
from distlib.locators import (SimpleScrapingLocator, PyPIRPCLocator, PyPIJSONLocator, DirectoryLocator, DistPathLocator,
                              AggregatingLocator, JSONLocator, DependencyFinder, locate, get_all_distribution_names,
                              default_locator, Page)

HERE = os.path.abspath(os.path.dirname(__file__))

PYPI_RPC_HOST = 'http://python.org/pypi'

PYPI_WEB_HOST = os.environ.get('PYPI_WEB_HOST', 'https://pypi.org/simple/')


class LocatorTestCase(DistlibTestCase):

    def test_page_links_linear(self):
        url = 'https://example.org/simple/foo/'
        links = [
            ('<a href="a.zip">', 'a.zip', ''),
            ('<a rel="download" href="a.zip">', 'a.zip', 'download'),
            ("<a rel='homepage' href='a.zip'>", 'a.zip', 'homepage'),
            ('<a rel=download href=a.zip>', 'a.zip', 'download'),
            ('<a rel= href=a.zip>', 'a.zip', ''),
            ('<a href="a.zip" rel="download">', 'a.zip', 'download'),
            ('<a href=a.zip rel=homepage>', 'a.zip', 'homepage'),
        ]
        for html, name, rel in links:
            self.assertEqual(Page(html, url).links, [(url + name, rel)])
        # These took many minutes when the time was quadratic
        size = 1000000
        for junk in ('rel=' * (size // 4), 'rel=' + ' ' * size):
            page = Page(junk + '><a href="a.zip">', url)
            self.assertEqual(page.links, [(url + 'a.zip', '')])
        junk = '<a href=' * (size // 8)
        names = SimpleScrapingLocator._distname_re.findall(junk + '<a href="foo/">foo</a>')
        self.assertEqual(names, ['foo'])

    @unittest.skipIf('SKIP_ONLINE' in os.environ, 'Skipping online test')
    @unittest.skipUnless(ssl, 'SSL required for this test.')
    def test_xmlrpc(self):
        locator = PyPIRPCLocator(PYPI_RPC_HOST)
        try:
            try:
                result = locator.get_project('sarge')
            except Exception:  # pragma: no cover
                raise unittest.SkipTest('PyPI XML-RPC not available')
            self.assertIn('0.1', result)
            dist = result['0.1']
            self.assertEqual(dist.name, 'sarge')
            self.assertEqual(dist.version, '0.1')
            possible = ('https://pypi.org/packages/source/s/sarge/'
                        'sarge-0.1.tar.gz', 'http://pypi.org/packages/source/s/sarge/'
                        'sarge-0.1.tar.gz')
            self.assertIn(dist.source_url, possible)
            self.assertEqual(dist.digest, ('md5', '961ddd9bc085fdd8b248c6dd96ceb1c8'))
            try:
                names = locator.get_distribution_names()
            except Exception:  # pragma: no cover
                raise unittest.SkipTest('PyPI XML-RPC not available')
            self.assertGreater(len(names), 25000)
        finally:
            locator.client('close')()

    @unittest.skipIf('SKIP_ONLINE' in os.environ, 'Skipping online test')
    @unittest.skipUnless(ssl, 'SSL required for this test.')
    def test_json(self):
        locator = PyPIJSONLocator(PYPI_RPC_HOST)
        result = locator.get_project('sarge')
        LATEST_SARGE_VERSION = '0.1.4'
        LATEST_SARGE_HASHES = (
            ('md5', '285013875aa908ef1417055d3e74a00a'),
            ('sha256', '59f93216723ddd9062d17cbbb90ed9e69267b84825cf0bde0b7f8d934c424823'),
        )
        self.assertIn(LATEST_SARGE_VERSION, result)
        dist = result[LATEST_SARGE_VERSION]
        self.assertEqual(dist.name, 'sarge')
        self.assertEqual(dist.version, LATEST_SARGE_VERSION)
        path = '/sarge-%s.tar.gz' % LATEST_SARGE_VERSION
        for url in dist.download_urls:
            self.assertTrue(url.endswith(path))
        self.assertIn(dist.digests[url], LATEST_SARGE_HASHES)
        self.assertRaises(NotImplementedError, locator.get_distribution_names)

    @unittest.skipIf('SKIP_ONLINE' in os.environ, 'Skipping online test')
    @unittest.skipUnless(ssl, 'SSL required for this test.')
    def test_scraper(self):
        locator = SimpleScrapingLocator('https://pypi.org/simple/')
        for name in ('sarge', 'Sarge'):
            result = locator.get_project(name)
            self.assertIn('0.1', result)
            dist = result['0.1']
            self.assertEqual(dist.name, 'sarge')
            self.assertEqual(dist.version, '0.1')
            self.assertTrue(dist.source_url.endswith('/sarge-0.1.tar.gz'))
            SARGE_HASHES = (
                ('md5', '961ddd9bc085fdd8b248c6dd96ceb1c8'),
                ('sha256', 'ec2ec0b1c9ed9a77f9b4322c16e4954c93aa00d974a1af931b18eb751e377dfe'),
            )
            self.assertIn(dist.digest, SARGE_HASHES)
        # Test to check issue #112 fix.
        locator.wheel_tags = [('cp27', 'cp27m', 'win_amd64'), ('cp35', 'cp35m', 'win32')]
        result = locator.get_project('simplejson')
        urls = result['urls'].get('3.16.0')
        self.assertTrue(urls)
        self.assertEqual(3, len(urls))
        expected = set([
            'simplejson-3.16.0-cp27-cp27m-win_amd64.whl', 'simplejson-3.16.0-cp35-cp35m-win32.whl',
            'simplejson-3.16.0.tar.gz'
        ])
        for u in urls:
            p = posixpath.split(urlparse(u).path)[-1]
            self.assertIn(p, expected)
        return
        # The following is too slow
        names = locator.get_distribution_names()
        self.assertGreater(len(names), 25000)

    @unittest.skipIf('SKIP_ONLINE' in os.environ, 'Skipping online test')
    @unittest.skipUnless(ssl, 'SSL required for this test.')
    def test_unicode_project_name(self):
        # Just checking to see that no exceptions are raised.
        NAME = '\u2603'
        locator = SimpleScrapingLocator('https://pypi.org/simple/')
        result = locator.get_project(NAME)
        expected = {'urls': {}, 'digests': {}}
        self.assertEqual(result, expected)
        locator = PyPIJSONLocator('https://pypi.org/pypi/')
        result = locator.get_project(NAME)
        self.assertEqual(result, expected)

    def test_should_queue_non_public_hosts(self):
        locator = SimpleScrapingLocator('https://index.example.com/simple/')
        referrer = 'https://index.example.com/simple/project/'
        blocked = [
            'http://localhost/admin',
            'http://sub.localhost/admin',
            'http://localhost./admin',
            'http://127.0.0.1/admin',
            'http://127.1/admin',
            'http://2130706433/admin',
            'http://0x7f000001/admin',
            'http://0177.0.0.1/admin',
            'http://[::1]/admin',
            'http://[::ffff:127.0.0.1]/admin',
            'http://169.254.169.254/latest/meta-data/',
            'http://10.0.0.1/admin',
            'http://172.16.0.1/admin',
            'http://192.168.1.1/admin',
            'http://0.0.0.0/admin',
            'http://[fd00::1]/admin',
            'http://[fe80::1]/admin',
            'http://example.com@127.0.0.1/admin',
            'http://LOCALHOST/admin',
            'http://100.64.0.1/admin',
            'http://192.0.0.1/admin',
            'http://192.0.2.1/admin',
            'http://192.88.99.1/admin',
            'http://198.18.0.1/admin',
            'http://198.19.0.1/admin',
            'http://198.51.100.1/admin',
            'http://203.0.113.1/admin',
            'http://224.0.0.1/admin',
            'http://240.0.0.1/admin',
            'http://[2001:db8::1]/admin',
            'http://[3fff::1]/admin',
            'http://[2001:2::1]/admin',
            'http://[2001:10::1]/admin',
            'http://[2001:20::1]/admin',
            'http://[2002:7f00:1::]/admin',
            'http://[2001:0:7f00:1::]/admin',
            'http://[fe80::1%25eth0]/admin',
            'http://[1::2::3]/admin',
        ]
        for rel in ('homepage', 'download'):
            for link in blocked:
                self.assertFalse(
                    locator._should_queue(link, referrer, rel), link)
        allowed = [
            'https://example.com/project/',
            'https://8.8.8.8/project/',
            'https://[2606:4700:4700::1111]/project/',
            'https://100.63.0.1/project/',
            'https://100.128.0.1/project/',
            'https://172.15.0.1/project/',
            'https://172.32.0.1/project/',
            'https://192.169.0.1/project/',
            'https://192.0.1.1/project/',
            'https://192.88.98.1/project/',
            'https://198.20.0.1/project/',
            'https://198.51.101.1/project/',
            'https://203.0.114.1/project/',
            'https://223.255.255.1/project/',
            'https://169.253.0.1/project/',
            'https://09.0.0.1/project/',
            'https://[2002:808:808::]/project/',
            'https://[2001:0:808:808::]/project/',
            'https://[2606:4700:4700:0:0:0:0:1111]/project/',
            'https://[::ffff:8.8.8.8]/project/',
        ]
        for link in allowed:
            self.assertTrue(
                locator._should_queue(link, referrer, 'homepage'), link)

    def test_should_queue_private_index_same_host(self):
        locator = SimpleScrapingLocator('http://192.168.1.10:8000/simple/')
        referrer = 'http://192.168.1.10:8000/simple/project/'
        self.assertTrue(locator._should_queue(
            'http://192.168.1.10:8000/project/', referrer, 'homepage'))
        self.assertFalse(locator._should_queue(
            'http://192.168.1.11/project/', referrer, 'homepage'))
        locator = SimpleScrapingLocator('http://127.0.0.1:8000/simple/')
        referrer = 'http://127.0.0.1:8000/simple/project/'
        self.assertTrue(locator._should_queue(
            'http://2130706433:8000/project/', referrer, 'download'))
        locator = SimpleScrapingLocator('http://localhost:8000/simple/')
        referrer = 'http://localhost:8000/simple/project/'
        self.assertTrue(locator._should_queue(
            'http://localhost:8000/project/', referrer, 'homepage'))
        self.assertFalse(locator._should_queue(
            'http://127.0.0.1:8000/project/', referrer, 'homepage'))

    def test_redirect_to_non_public_host_refused(self):
        # _should_queue() refuses direct links to non-public hosts, but a
        # queued public page could still redirect the fetch to one.
        from distlib import locators
        from distlib.compat import Request, URLError

        locator = SimpleScrapingLocator('https://index.example.com/simple/')
        handler = [h for h in locator.opener.handlers
                   if isinstance(h, locators.RedirectHandler)][0]
        req = Request('https://index.example.com/simple/project/')
        for location in ('http://127.0.0.1/admin',
                         'http://2130706433/admin',
                         'http://[::ffff:127.0.0.1]/admin',
                         'http://169.254.169.254/latest/meta-data/',
                         'http://10.0.0.1/admin',
                         'http://localhost/admin',
                         '//192.168.1.1/admin'):
            with self.assertRaises(URLError, msg=location):
                handler.http_error_302(req, None, 302, 'Found',
                                       {'location': location})

        # Public redirects and relative redirects are still followed.
        followed = []
        original = locators.BaseRedirectHandler.http_error_302
        locators.BaseRedirectHandler.http_error_302 = (
            lambda self, req, fp, code, msg, headers:
            followed.append(headers['location']))
        try:
            handler.http_error_302(req, None, 302, 'Found',
                                   {'location': 'https://example.com/p/'})
            handler.http_error_302(req, None, 302, 'Found',
                                   {'location': '/simple/other/'})
            # A configured private index may redirect within its own
            # host (including an equivalent spelling of it), but not
            # to a different non-public host.
            private = SimpleScrapingLocator('http://127.0.0.1:8000/simple/')
            phandler = [h for h in private.opener.handlers
                        if isinstance(h, locators.RedirectHandler)][0]
            preq = Request('http://127.0.0.1:8000/simple/project/')
            phandler.http_error_302(
                preq, None, 302, 'Found',
                {'location': 'http://2130706433:8000/simple/other/'})
            with self.assertRaises(URLError):
                phandler.http_error_302(
                    preq, None, 302, 'Found',
                    {'location': 'http://127.0.0.2:8000/admin'})
        finally:
            locators.BaseRedirectHandler.http_error_302 = original
        self.assertEqual(len(followed), 3)

    def test_ip_literal_helpers(self):
        from distlib.locators import (_parse_ip_literal, _is_non_public_host,
                                      _normalized_host)
        self.assertEqual(_parse_ip_literal('127.1'), (4, 2130706433))
        self.assertEqual(_parse_ip_literal('0x7f000001'), (4, 2130706433))
        self.assertEqual(_normalized_host('2130706433'), '4:2130706433')
        self.assertEqual(_normalized_host('EXAMPLE.com.'), 'example.com')
        for host in (None, '', 'example.com', '1.2.3.4.5', '1..2',
                     '256.1.1.1', '4294967296', '0xzz', '1::2::3',
                     '::ffff:999.1.1.1', '::ffff:example.com',
                     '1:2:3:4:5:6:7::8', '1:2:3', '12345::', 'gggg::'):
            self.assertIsNone(_parse_ip_literal(host), host)
            self.assertFalse(_is_non_public_host(host), host)
        self.assertEqual(_normalized_host(None), '')
        self.assertEqual(_normalized_host(''), '')

    def test_dir(self):
        d = os.path.join(HERE, 'fake_archives')
        locator = DirectoryLocator(d)
        expected = os.path.join(HERE, 'fake_archives', 'subdir', 'subsubdir', 'Flask-0.9.tar.gz')

        def get_path(url):
            t = urlparse(url)
            return url2pathname(t.path)

        for name in ('flask', 'Flask'):
            result = locator.get_project(name)
            self.assertIn('0.9', result)
            dist = result['0.9']
            self.assertEqual(dist.name, 'Flask')
            self.assertEqual(dist.version, '0.9')
            self.assertEqual(os.path.normcase(get_path(dist.source_url)), os.path.normcase(expected))
        names = locator.get_distribution_names()
        expected = set(['Flask', 'python-gnupg', 'coverage', 'Django'])
        if sys.version_info[:2] == (2, 7):
            expected.add('config')
        self.assertEqual(names, expected)

    def test_dir_nonrecursive(self):
        d = os.path.join(HERE, 'fake_archives')
        locator = DirectoryLocator(d, recursive=False)
        expected = os.path.join(HERE, 'fake_archives', 'subdir', 'subsubdir', 'Flask-0.9.tar.gz')

        def get_path(url):
            t = urlparse(url)
            return url2pathname(t.path)

        for name in ('flask', 'Flask'):
            result = locator.get_project(name)
            self.assertEqual(result, {'urls': {}, 'digests': {}})
        names = locator.get_distribution_names()
        expected = set(['coverage'])
        self.assertEqual(names, expected)

    def test_path(self):
        fakes = os.path.join(HERE, 'fake_dists')
        sys.path.insert(0, fakes)
        try:
            edp = DistributionPath(include_egg=True)
            locator = DistPathLocator(edp)
            cases = ('babar', 'choxie', 'strawberry', 'towel-stuff', 'coconuts-aster', 'bacon', 'grammar', 'truffles',
                     'banana', 'cheese')
            for name in cases:
                d = locator.locate(name, True)
                self.assertIsNotNone(d)
                r = locator.get_project(name)
                expected = {d.version: d, 'urls': {d.version: set([d.source_url])}, 'digests': {d.version: set([None])}}
                self.assertEqual(r, expected)
            d = locator.locate('nonexistent')
            self.assertIsNone(d)
            r = locator.get_project('nonexistent')
            self.assertTrue(len(r) == 2)

        finally:
            sys.path.pop(0)

    def test_aggregation_with_constraint(self):
        d = os.path.join(HERE, 'fake_archives')
        locator = AggregatingLocator(DirectoryLocator(d))
        dist = locator.locate('coverage (>= 3.4)')
        self.assertIsNotNone(dist)
        self.assertEqual(dist.version, '3.5.2')

    def test_aggregation_falls_through_locator(self):
        # See issue #18: a locator which has nothing for the project must not
        # stop the search in the locators after it.
        d = os.path.join(HERE, 'fake_archives')
        locator = AggregatingLocator(DirectoryLocator(os.path.join(d, 'subdir')), DirectoryLocator(d))
        dist = locator.locate('coverage (>= 3.4)')
        self.assertIsNotNone(dist)
        self.assertEqual(dist.version, '3.5.2')

    @unittest.skipIf('SKIP_ONLINE' in os.environ, 'Skipping online test')
    @unittest.skipUnless(ssl, 'SSL required for this test.')
    def test_aggregation(self):
        d = os.path.join(HERE, 'fake_archives')
        loc1 = DirectoryLocator(d)
        loc2 = SimpleScrapingLocator('https://pypi.org/simple/', timeout=5.0)
        locator = AggregatingLocator(loc1, loc2)
        exp1 = os.path.join(HERE, 'fake_archives', 'subdir', 'subsubdir', 'Flask-0.9.tar.gz')
        exp2 = '/Flask-0.9.tar.gz'
        result = locator.get_project('flask')
        self.assertEqual(len(result), 3)
        self.assertIn('0.9', result)
        dist = result['0.9']
        self.assertEqual(dist.name, 'Flask')
        self.assertEqual(dist.version, '0.9')
        scheme, _, path, _, _, _ = urlparse(dist.source_url)
        self.assertEqual(scheme, 'file')
        self.assertEqual(os.path.normcase(url2pathname(path)), os.path.normcase(exp1))
        locator.merge = True
        locator._cache.clear()
        result = locator.get_project('flask')
        self.assertGreater(len(result), 3)
        self.assertIn('0.9', result)
        dist = result['0.9']
        self.assertEqual(dist.name, 'Flask')
        self.assertEqual(dist.version, '0.9')
        self.assertTrue(dist.source_url.endswith(exp2))
        return
        # The following code is slow because it has
        # to get all the dist names by scraping :-(
        n1 = loc1.get_distribution_names()
        n2 = loc2.get_distribution_names()
        self.assertEqual(locator.get_distribution_names(), n1 | n2)

    @unittest.skipIf('SKIP_ONLINE' in os.environ, 'Skipping online test')
    @unittest.skipUnless(ssl, 'SSL required for this test.')
    @unittest.skipIf(True, 'Optimised metadata is not up-to-date')
    def test_dependency_finder(self):
        locator = AggregatingLocator(JSONLocator(),
                                     SimpleScrapingLocator('https://pypi.org/simple/', timeout=3.0),
                                     scheme='legacy')
        finder = DependencyFinder(locator)
        dists, problems = finder.find('irc (== 5.0.1)')
        self.assertFalse(problems)
        actual = sorted([d.name for d in dists])
        self.assertEqual(actual, ['hgtools', 'irc', 'pytest-runner', 'setuptools_scm'])
        dists, problems = finder.find('irc (== 5.0.1)', meta_extras=[':test:'])
        self.assertFalse(problems)
        actual = sorted([d.name for d in dists])
        # expected = [
        # 'atomicwrites',
        # 'attrs',
        # 'colorama',
        # 'hgtools',
        # 'importlib-metadata',
        # 'irc',
        # 'more-itertools',
        # 'packaging',
        # 'pathlib2',
        # 'pluggy',
        # 'py',
        # 'pyparsing',
        # 'pytest',
        # 'pytest-runner',
        # 'setuptools',
        # 'setuptools-scm',
        # 'setuptools_scm',
        # 'six',
        # 'wcwidth'
        # ]
        expected = ['hgtools', 'irc', 'pytest', 'pytest-runner', 'setuptools_scm']
        self.assertEqual(actual, expected)
        g = make_graph(dists)
        slist, cycle = g.topological_sort()
        self.assertFalse(cycle)
        names = [d.name for d in slist]
        expected = set([
            ('atomicwrites', 'six', 'importlib-metadata', 'more-itertools', 'attrs', 'pyparsing', 'setuptools',
             'setuptools_scm', 'setuptools-scm', 'wcwidth', 'colorama', 'py', 'pathlib2', 'pluggy', 'hgtools',
             'pytest-runner', 'packaging', 'irc', 'pytest'),
            ('atomicwrites', 'setuptools', 'importlib-metadata', 'more-itertools', 'attrs', 'wcwidth', 'pyparsing',
             'colorama', 'six', 'setuptools_scm', 'setuptools-scm', 'pluggy', 'packaging', 'py', 'hgtools',
             'pytest-runner', 'pathlib2', 'irc', 'pytest'),
            ('wcwidth', 'setuptools_scm', 'colorama', 'six', 'importlib-metadata', 'setuptools', 'setuptools-scm',
             'pyparsing', 'more-itertools', 'attrs', 'atomicwrites', 'pathlib2', 'packaging', 'pytest-runner',
             'hgtools', 'py', 'pluggy', 'irc', 'pytest'),
            ('setuptools', 'setuptools-scm', 'wcwidth', 'importlib-metadata', 'colorama', 'six', 'atomicwrites',
             'more-itertools', 'attrs', 'pyparsing', 'setuptools_scm', 'pluggy', 'pathlib2', 'packaging', 'py',
             'pytest-runner', 'hgtools', 'irc', 'pytest'),
            ('atomicwrites', 'setuptools', 'importlib-metadata', 'attrs', 'wcwidth', 'more-itertools', 'pyparsing',
             'colorama', 'six', 'setuptools_scm', 'setuptools-scm', 'pluggy', 'packaging', 'hgtools', 'pytest-runner',
             'pathlib2', 'py', 'irc', 'pytest'),
            ('wcwidth', 'setuptools_scm', 'more-itertools', 'colorama', 'six', 'importlib-metadata', 'setuptools',
             'setuptools-scm', 'atomicwrites', 'pyparsing', 'attrs', 'pathlib2', 'packaging', 'pytest-runner', 'py',
             'pluggy', 'hgtools', 'irc', 'pytest'),
            ('six', 'atomicwrites', 'setuptools', 'setuptools-scm', 'attrs', 'importlib-metadata', 'more-itertools',
             'wcwidth', 'colorama', 'pyparsing', 'setuptools_scm', 'pluggy', 'packaging', 'hgtools', 'py',
             'pytest-runner', 'pathlib2', 'irc', 'pytest'),
            ('wcwidth', 'setuptools_scm', 'more-itertools', 'six', 'setuptools', 'importlib-metadata', 'pyparsing',
             'setuptools-scm', 'atomicwrites', 'colorama', 'attrs', 'pathlib2', 'packaging', 'pytest-runner', 'hgtools',
             'py', 'pluggy', 'pytest', 'irc'),
            ('atomicwrites', 'importlib-metadata', 'attrs', 'pyparsing', 'wcwidth', 'colorama', 'setuptools',
             'more-itertools', 'six', 'setuptools_scm', 'setuptools-scm', 'pluggy', 'packaging', 'hgtools',
             'pytest-runner', 'pathlib2', 'py', 'irc', 'pytest'),
            ('atomicwrites', 'pyparsing', 'six', 'setuptools', 'importlib-metadata', 'more-itertools', 'attrs',
             'setuptools_scm', 'setuptools-scm', 'wcwidth', 'colorama', 'py', 'pathlib2', 'pluggy', 'hgtools',
             'pytest-runner', 'packaging', 'irc', 'pytest'),
            ('atomicwrites', 'setuptools', 'importlib-metadata', 'more-itertools', 'attrs', 'pyparsing', 'wcwidth',
             'colorama', 'six', 'setuptools_scm', 'setuptools-scm', 'pluggy', 'packaging', 'py', 'hgtools',
             'pytest-runner', 'pathlib2', 'irc', 'pytest'),
            ('wcwidth', 'setuptools_scm', 'more-itertools', 'six', 'setuptools', 'importlib-metadata', 'pyparsing',
             'setuptools-scm', 'atomicwrites', 'attrs', 'colorama', 'pathlib2', 'packaging', 'pytest-runner', 'hgtools',
             'py', 'pluggy', 'pytest', 'irc'),
            ('six', 'atomicwrites', 'setuptools', 'setuptools-scm', 'attrs', 'importlib-metadata', 'more-itertools',
             'wcwidth', 'pyparsing', 'colorama', 'setuptools_scm', 'pluggy', 'packaging', 'hgtools', 'py',
             'pytest-runner', 'pathlib2', 'irc', 'pytest'),
            ('pytest', 'setuptools_scm', 'hgtools', 'pytest-runner', 'irc'),
            ('pytest', 'setuptools_scm', 'pytest-runner', 'hgtools', 'irc'),
            ('setuptools_scm', 'pytest', 'hgtools', 'pytest-runner', 'irc'),
        ])
        self.assertIn(tuple(names), expected)

        # Test with extras
        dists, problems = finder.find('Jinja2 (== 2.6)')
        self.assertFalse(problems)
        actual = sorted([d.name_and_version for d in dists])
        self.assertEqual(actual, ['Jinja2 (2.6)'])
        dists, problems = finder.find('Jinja2 [i18n] (== 2.6)')
        self.assertFalse(problems)
        actual = sorted([d.name_and_version for d in dists])
        self.assertEqual(actual[-2], 'Jinja2 (2.6)')
        self.assertTrue(actual[-1].startswith('pytz ('))
        self.assertTrue(actual[0].startswith('Babel ('))
        actual = [d.build_time_dependency for d in dists]
        self.assertEqual(actual, [False, False, False])

        # Now test with extra in dependency
        locator.clear_cache()
        dummy = make_dist('dummy', '0.1')
        dummy.metadata.run_requires = [{'requires': ['Jinja2 [i18n] (<2.8)']}]
        dists, problems = finder.find(dummy)
        self.assertFalse(problems)
        actual = sorted([d.name_and_version for d in dists])
        self.assertTrue(actual[0].startswith('Babel ('))
        locator.clear_cache()
        dummy.metadata.run_requires = [{'requires': ['Jinja2']}]
        dists, problems = finder.find(dummy)
        self.assertFalse(problems)
        actual = sorted([d.name_and_version for d in dists])
        self.assertTrue(actual[0].startswith('Jinja2 ('))

    @unittest.skipIf('SKIP_ONLINE' in os.environ, 'Skipping online test')
    @unittest.skipUnless(ssl, 'SSL required for this test.')
    def test_get_all_dist_names(self):
        for url in (None, PYPI_RPC_HOST):
            try:
                all_dists = get_all_distribution_names(url)
            except Exception:  # pragma: no cover
                raise unittest.SkipTest('PyPI XML-RPC not available')
            self.assertGreater(len(all_dists), 0)

    def test_url_preference(self):
        cases = (('https://netloc/path', 'http://netloc/path'), ('http://pypi.org/path', 'http://netloc/path'),
                 ('http://netloc/B', 'http://netloc/A'))
        for url1, url2 in cases:
            self.assertEqual(default_locator.prefer_url(url1, url2), url1)

    @unittest.skipIf('SKIP_ONLINE' in os.environ, 'Skipping online test')
    @unittest.skipUnless(ssl, 'SSL required for this test.')
    def test_prereleases(self):
        locator = AggregatingLocator(JSONLocator(),
                                     SimpleScrapingLocator('https://pypi.org/simple/', timeout=3.0),
                                     scheme='legacy')
        REQT = 'SQLAlchemy (>0.5.8, < 0.6)'
        finder = DependencyFinder(locator)
        d = locator.locate(REQT)
        self.assertIsNone(d)
        d = locator.locate(REQT, True)
        self.assertIsNotNone(d)
        self.assertEqual(d.name_and_version, 'SQLAlchemy (0.6beta3)')
        dist = make_dist('dummy', '0.1')
        dist.metadata.run_requires = [{'requires': [REQT]}]
        dists, problems = finder.find(dist, prereleases=True)
        self.assertFalse(problems)
        actual = sorted(dists, key=lambda o: o.name_and_version)
        self.assertEqual(actual[0].name_and_version, 'SQLAlchemy (0.6beta3)')
        dists, problems = finder.find(dist)
        # Test changed since now prereleases as found as a last resort.
        # self.assertEqual(dists, set([dist]))
        # self.assertEqual(len(problems), 1)
        # problem = problems.pop()
        # self.assertEqual(problem, ('unsatisfied', REQT))
        self.assertEqual(dists, set([actual[0], dist]))
        self.assertFalse(problems)

    @unittest.skipIf('SKIP_ONLINE' in os.environ, 'Skipping online test')
    @unittest.skipUnless(ssl, 'SSL required for this test.')
    def test_dist_reqts(self):
        r = 'config <=0.3.9'
        dist = default_locator.locate(r)
        self.assertIsNotNone(dist)
        self.assertIsNone(dist.extras)
        self.assertTrue(dist.matches_requirement(r))
        self.assertFalse(dist.matches_requirement('config == 0.4.0'))

    @unittest.skipIf('SKIP_ONLINE' in os.environ, 'Skipping online test')
    @unittest.skipUnless(ssl, 'SSL required for this test.')
    def test_dist_reqts_extras(self):
        r = 'config[doc,test](<=0.3.9)'
        dist = default_locator.locate(r)
        self.assertIsNotNone(dist)
        self.assertTrue(dist.matches_requirement(r))
        self.assertEqual(dist.extras, ['doc', 'test'])

    @unittest.skipIf('SKIP_ONLINE' in os.environ, 'Skipping online test')
    @unittest.skipUnless(ssl, 'SSL required for this test.')
    def test_all_versions(self):
        d = default_locator.get_project('setuptools')
        self.assertTrue('urls' in d)
        d = d['urls']
        expected = set([
            'setuptools-0.6b1.zip',
            'setuptools-0.6b2.zip',
            'setuptools-0.6b3.zip',
            'setuptools-0.6b4.zip',
            'setuptools-0.6c10.tar.gz',
            'setuptools-0.6c11.tar.gz',
            # 'setuptools-0.6c12dev-r88997.tar.gz',
            # 'setuptools-0.6c12dev-r88998.tar.gz',
            # 'setuptools-0.6c12dev-r89000.tar.gz',
            'setuptools-0.6c1.zip',
            'setuptools-0.6c2.zip',
            'setuptools-0.6c3.tar.gz',
            'setuptools-0.6c4.tar.gz',
            'setuptools-0.6c5.tar.gz',
            'setuptools-0.6c6.tar.gz',
            'setuptools-0.6c7.tar.gz',
            'setuptools-0.6c8.tar.gz',
            'setuptools-0.6c9.tar.gz',
            'setuptools-0.7.2.tar.gz',
            'setuptools-0.7.3.tar.gz',
            'setuptools-0.7.4.tar.gz',
            'setuptools-0.7.5.tar.gz',
            'setuptools-0.7.6.tar.gz',
            'setuptools-0.7.7.tar.gz',
            'setuptools-0.7.8.tar.gz',
            'setuptools-0.8.tar.gz',
            'setuptools-0.9.1.tar.gz',
            'setuptools-0.9.2.tar.gz',
            'setuptools-0.9.3.tar.gz',
            'setuptools-0.9.4.tar.gz',
            'setuptools-0.9.5.tar.gz',
            'setuptools-0.9.6.tar.gz',
            'setuptools-0.9.7.tar.gz',
            'setuptools-0.9.8.tar.gz',
            'setuptools-0.9.tar.gz',
            'setuptools-1.0.tar.gz',
            'setuptools-1.1.1.tar.gz',
            'setuptools-1.1.2.tar.gz',
            'setuptools-1.1.3.tar.gz',
            'setuptools-1.1.4.tar.gz',
            'setuptools-1.1.5.tar.gz',
            'setuptools-1.1.6.tar.gz',
            'setuptools-1.1.7.tar.gz',
            'setuptools-1.1.tar.gz',
            'setuptools-1.2.tar.gz',
            'setuptools-1.3.1.tar.gz',
            'setuptools-1.3.2.tar.gz',
            'setuptools-1.3.tar.gz',
            'setuptools-1.4.1.tar.gz',
            'setuptools-1.4.2.tar.gz',
            'setuptools-1.4.tar.gz',
            'setuptools-2.0.1.tar.gz',
            'setuptools-2.0.2.tar.gz',
            'setuptools-2.0.tar.gz',
            'setuptools-2.1.1.tar.gz',
            'setuptools-2.1.2.tar.gz',
            'setuptools-2.1.tar.gz',
            'setuptools-2.2.tar.gz',
            'setuptools-3.0.1.tar.gz',
            'setuptools-3.0.1.zip',
            'setuptools-3.0.2.tar.gz',
            'setuptools-3.0.2.zip',
            'setuptools-3.0.tar.gz',
            'setuptools-3.0.zip',
            'setuptools-3.1.tar.gz',
            'setuptools-3.1.zip',
            'setuptools-3.2.tar.gz',
            'setuptools-3.2.zip',
            'setuptools-3.3.tar.gz',
            'setuptools-3.3.zip',
            'setuptools-3.4.1.tar.gz',
            'setuptools-3.4.1.zip',
            'setuptools-3.4.2.tar.gz',
            'setuptools-3.4.2.zip',
            'setuptools-3.4.3.tar.gz',
            'setuptools-3.4.3.zip',
            'setuptools-3.4.4.tar.gz',
            'setuptools-3.4.4.zip',
            'setuptools-3.4.tar.gz',
            'setuptools-3.4.zip',
            'setuptools-3.5.1.tar.gz',
            'setuptools-3.5.1.zip',
            'setuptools-3.5.2.tar.gz',
            'setuptools-3.5.2.zip',
            'setuptools-3.5.tar.gz',
            'setuptools-3.5.zip',
            'setuptools-3.6.tar.gz',
            'setuptools-3.6.zip',
            'setuptools-3.7.1.tar.gz',
            'setuptools-3.7.1.zip',
            'setuptools-3.7.tar.gz',
            'setuptools-3.7.zip',
            'setuptools-3.8.1.tar.gz',
            'setuptools-3.8.1.zip',
            'setuptools-3.8.tar.gz',
            'setuptools-3.8.zip',
            'setuptools-4.0.1.tar.gz',
            'setuptools-4.0.1.zip',
            'setuptools-4.0.tar.gz',
            'setuptools-4.0.zip',
            'setuptools-5.0.1.tar.gz',
            'setuptools-5.0.1.zip',
            'setuptools-5.0.2.tar.gz',
            'setuptools-5.0.2.zip',
            'setuptools-5.0.tar.gz',
            'setuptools-5.0.zip',
            'setuptools-5.1.tar.gz',
            'setuptools-5.1.zip',
            'setuptools-5.2.tar.gz',
            'setuptools-5.2.zip',
            'setuptools-5.3.tar.gz',
            'setuptools-5.3.zip',
            'setuptools-5.4.1.tar.gz',
            'setuptools-5.4.1.zip',
            'setuptools-5.4.2.tar.gz',
            'setuptools-5.4.2.zip',
            'setuptools-5.4.tar.gz',
            'setuptools-5.4.zip',
            'setuptools-5.5.1.tar.gz',
            'setuptools-5.5.1.zip',
            'setuptools-5.5.tar.gz',
            'setuptools-5.5.zip',
            'setuptools-5.6.tar.gz',
            'setuptools-5.6.zip',
            'setuptools-5.7.tar.gz',
            'setuptools-5.7.zip',
            'setuptools-5.8.tar.gz',
            'setuptools-5.8.zip',
            'setuptools-6.0.1.tar.gz',
            'setuptools-6.0.1.zip',
            'setuptools-6.0.2.tar.gz',
            'setuptools-6.0.2.zip',
        ])
        actual = set()
        for k, v in d.items():
            for url in v:
                _, _, path, _, _, _ = urlparse(url)
                filename = path.rsplit('/', 1)[-1]
                actual.add(filename)
        self.assertEqual(actual & expected, expected)

    @unittest.skipIf('SKIP_ONLINE' in os.environ, 'Skipping online test')
    @unittest.skipUnless(ssl, 'SSL required for this test.')
    def test_nonexistent(self):
        # See Issue #58
        d = locate('foobarbazbishboshboo')
        self.assertTrue(d is None or isinstance(d, Distribution))

    def test_decompression_limit(self):
        """
        Test that decompression doesn't use too much memory
        """

        def make_data(payload):
            buf = io.BytesIO()
            with gzip.GzipFile(fileobj=buf, mode='wb', compresslevel=9) as f:
                f.write(payload)
            gzipped_data = buf.getvalue()
            buf = io.BytesIO()
            deflated_data = zlib.compress(payload, 9)
            return (gzipped_data, deflated_data)

        locator = SimpleScrapingLocator('https://pypi.org/simple/')
        locator.decode_size_limit = 25000
        # Deterministic, moderately compressible test data
        block = b'ABCDEFGHIJKLMNOPQRSTUVWXYZ012345abcdefghijklmnopqrstuvwxyz6789+/'
        size = locator.decode_size_limit + 1  # just bigger than limit
        repetitions = (size + len(block) - 1) // len(block)
        payload = (block * repetitions)[:size]
        gzipped_data, deflated_data = make_data(payload)
        for encoding, data in (('gzip', gzipped_data), ('deflate', deflated_data)):
            decoder = locator.decoders[encoding]
            with self.assertRaises(DistlibException) as ctx:
                decoder(data)
            self.assertIn('Decompressed index response exceeds ', str(ctx.exception))

        payload = payload[:-1]  # at limit
        gzipped_data, deflated_data = make_data(payload)
        for encoding, data in (('gzip', gzipped_data), ('deflate', deflated_data), ('none', payload)):
            decoder = locator.decoders[encoding]
            actual = decoder(data)
            self.assertEqual(actual, payload)

    def test_plain_response_limit(self):
        # The size cap must also apply to unencoded index responses, which
        # never pass through the decompression cap.
        locator = SimpleScrapingLocator('https://pypi.org/simple/')
        locator.decode_size_limit = 25000
        payload = b'A' * (locator.decode_size_limit + 1)
        with self.assertRaises(DistlibException):
            locator._read_response(io.BytesIO(payload))
        payload = payload[:-1]  # at limit
        self.assertEqual(locator._read_response(io.BytesIO(payload)), payload)


if __name__ == '__main__':  # pragma: no cover
    import logging
    logging.basicConfig(level=logging.DEBUG, filename='run/test_locators.log', filemode='w', format='%(message)s')
    unittest.main()
