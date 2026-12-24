#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');

const cheerio = require('cheerio');
const cheerioSlim = require('cheerio/slim');
const cheerioLegacy = require('cheerio-without-node-native');

for (const [name, api] of [['cheerio', cheerio], ['cheerio/slim', cheerioSlim], ['cheerio-without-node-native', cheerioLegacy]]) {
  assert.equal(typeof api.load, 'function', `${name}: load must be exported`);
  assert.equal(typeof api.default.load, 'function', `${name}: default.load must be exported`);
  assert.equal(api.load, api.default.load, `${name}: default and named load must point to the same loader`);
}

const $ = cheerio.load(`<!doctype html>
<html><body>
  <ul id="items">
    <li class="entry a" data-id="1" data-count="2">One <b>bold</b></li>
    <li class="entry b" data-id="2" data-json='{"ok":true}'>Two</li>
    <li class="entry c" data-id="3">Three</li>
  </ul>
  <input id="name" value="initial">
  <textarea id="notes">hello</textarea>
  <select id="choice"><option value="a">A</option><option value="b" selected>B</option></select>
  <p id="styled" style="color: red">Styled</p>
</body></html>`);

assert.equal($('li').length, 3);
assert.equal($('li').get(0).tagName, 'LI');
assert.equal($('li').toArray().length, 3);
assert.equal([...$('li')].length, 3);
assert.equal($('li').first().text(), 'One bold');
assert.equal($('li').last().text(), 'Three');
assert.equal($('li').eq(1).attr('data-id'), '2');
assert.equal($('li').first().data('id'), 1);
assert.equal($('li').first().data('count'), 2);
assert.deepEqual($('li').eq(1).data('json'), { ok: true });
assert.equal($('li').eq(1).missing, undefined);
assert.equal($('li').attr('missing'), undefined);

assert.equal($('li.a').hasClass('entry'), true);
assert.equal($('ul').find('li.b').text(), 'Two');
assert.equal($('ul').children('li').length, 3);
assert.equal($('li').first().children().length, 1);
assert.equal($('li').first().contents().length, 2);
assert.equal($('li').first().children('b').text(), 'bold');
assert.equal($('b').parent().attr('class'), 'entry a');
assert.equal($('b').parents('ul').attr('id'), 'items');
assert.equal($('b').closest('li').attr('data-id'), '1');
assert.equal($('li').first().next().attr('data-id'), '2');
assert.equal($('li').last().prev().attr('data-id'), '2');
assert.equal($('li.b').siblings().length, 2);
assert.equal($('li').index($('li.c')), 2);

assert.equal($('li').filter('.b').text(), 'Two');
assert.equal($('li').filter((index, node) => index === 0).attr('data-id'), '1');
assert.equal($('li').not('.b').length, 2);
assert.equal($('ul').has('li.c').length, 1);
assert.equal($('li.b').is('.entry'), true);
assert.equal($('li.b').is('span'), false);
const mapped = $('li').map((index, node) => node.getAttribute('data-id'));
assert.deepEqual(mapped, ['1', '2', '3']);
const seen = [];
$('li').each((index, node) => seen.push(`${index}:${node.getAttribute('data-id')}`));
assert.deepEqual(seen, ['0:1', '1:2', '2:3']);

$('li.a').addClass('highlight').removeClass('a');
assert.equal($('li').first().hasClass('highlight'), true);
assert.equal($('li').first().hasClass('a'), false);
$('li.a, li.highlight').toggleClass('toggle');
assert.equal($('li').first().hasClass('toggle'), true);
$('li').first().toggleClass('toggle', false);
assert.equal($('li').first().hasClass('toggle'), false);

$('li').first().attr({ title: 'First', 'data-added': 'yes' });
assert.equal($('li').first().attr('title'), 'First');
assert.equal($('li').first().attr('data-added'), 'yes');
$('li').first().removeAttr('title data-added');
assert.equal($('li').first().attr('title'), undefined);
assert.equal($('li').first().attr('data-added'), undefined);
assert.equal($('li').first().prop('tagName'), 'LI');
assert.equal($('li').first().prop('textContent'), 'One bold');

assert.equal($('#name').val(), 'initial');
assert.equal($('#notes').val(), 'hello');
assert.equal($('#choice').val(), 'b');
$('#name').val('changed');
assert.equal($('#name').val(), 'changed');
assert.equal($('#styled').css('color'), 'red');
$('#styled').css({ color: 'blue', fontWeight: '600' });
assert.equal($('#styled').css('color'), 'blue');

const $fragment = cheerio.load('<div id="target"></div>');
$fragment('#target').append('<span class="append">A</span>');
$fragment('#target').prepend('<span class="prepend">P</span>');
$fragment('span.append').after('<span class="after">F</span>');
$fragment('span.append').before('<span class="before">B</span>');
assert.equal($fragment('#target').children().length, 4);
assert.deepEqual(
  $fragment('#target').children().toArray().map((node) => node.getAttribute('class')),
  ['prepend', 'before', 'append', 'after'],
);
$fragment('span.before').replaceWith('<em class="replace">R</em>');
assert.equal($fragment('em.replace').length, 1);
assert.equal($fragment('span.before').length, 0);
$fragment('span.after').remove();
assert.equal($fragment('span.after').length, 0);
$fragment('span.prepend').wrap('<section class="wrapper"></section>');
assert.equal($fragment('span.prepend').parent().attr('class'), 'wrapper');
const cloned = $fragment('span.append').clone();
assert.equal(cloned.length, 1);
assert.notEqual(cloned.get(0), $fragment('span.append').get(0));
$fragment('#target').empty();
assert.equal($fragment('#target').children().length, 0);
assert.equal($fragment('#target').html(), '');

const $nested = cheerio.load('<div><p>Hello <b>world</b></p></div>');
assert.equal($nested('p').text(), 'Hello world');
assert.equal($nested('p').html(), 'Hello <b>world</b>');
$nested('p').text('plain <x>');
assert.equal($nested('p').text(), 'plain <x>');
assert.equal($nested('b').length, 0);
$nested('p').html('<i>bold</i>');
assert.equal($nested('i').text(), 'bold');
assert.equal($nested('p').outerHTML(), '<p><i>bold</i></p>');
assert.equal(String($nested('i')), '<i>bold</i>');

assert.deepEqual($.parseHTML('<p>a</p><p>b</p>').map((node) => node.tagName), ['P', 'P']);
assert.equal($nested.html(), $nested.root().html());
assert.equal($nested.html('i'), '<i>bold</i>');
assert.equal($.contains($nested('div').get(0), $nested('i').get(0)), true);
assert.equal($.contains($nested('i').get(0), $nested('div').get(0)), false);
assert.equal($('.does-not-exist').length, 0);
assert.equal($('ul').find(':::').length, 0);

const detached = $('<section><span>new</span></section>');
assert.equal(detached.length, 1);
assert.equal(detached.find('span').text(), 'new');
assert.equal(cheerioSlim.load('<p id="slim">slim</p>')('#slim').text(), 'slim');
assert.equal(cheerioLegacy.load('<p id="legacy">legacy</p>')('#legacy').text(), 'legacy');

console.log('cheerio compatibility tests passed: parser-only API, mutations and aliases');
