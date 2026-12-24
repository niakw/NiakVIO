'use strict';

/*
 * Parser-only Cheerio compatibility layer for provider execution.
 *
 * NiakVIO runs provider code in a restricted worker. Providers only need DOM
 * parsing and selection, never Cheerio's Undici transport helpers. This local
 * package keeps the familiar `load`/`$` surface while delegating parsing and
 * CSS selection to node-html-parser 9, whose dependency tree has no known
 * high or moderate advisories in the pinned lockfile.
 */

const { parse, NodeType } = require('node-html-parser');

const ELEMENT_NODE = NodeType && NodeType.ELEMENT_NODE ? NodeType.ELEMENT_NODE : 1;
const TEXT_NODE = NodeType && NodeType.TEXT_NODE ? NodeType.TEXT_NODE : 3;

function isNode(value) {
  return Boolean(value && typeof value === 'object' && typeof value.nodeType === 'number');
}

function isElement(node) {
  return isNode(node) && node.nodeType === ELEMENT_NODE;
}

function parseHtml(html) {
  return parse(String(html == null ? '' : html), {
    comment: true,
    blockTextElements: {
      script: true,
      noscript: true,
      style: true,
      textarea: true,
    },
  });
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function textOf(node) {
  if (!isNode(node)) return '';
  if (node.nodeType === TEXT_NODE) {
    return node.rawText != null ? String(node.rawText) : String(node.textContent || '');
  }
  if (typeof node.textContent === 'string') return node.textContent;
  if (typeof node.rawText === 'string') return node.rawText;
  return '';
}

function contentNodes(content) {
  if (content == null || content === false) return [];
  if (Array.isArray(content)) return content.flatMap(contentNodes);
  if (content instanceof Selection) return content.nodes.slice();
  if (isNode(content)) return [content];
  if (typeof content === 'string' || typeof content === 'number') {
    return parseHtml(String(content)).childNodes.filter(isNode);
  }
  return contentNodes(String(content));
}

function topLevelNodes(root) {
  if (!root) return [];
  if (typeof root.querySelectorAll === 'function') {
    try {
      const selected = root.querySelectorAll(':root > *');
      if (selected.length) return selected;
    } catch {}
  }
  return (root.childNodes || []).filter(isNode);
}

function matchesSelector(node, selector, index) {
  if (typeof selector === 'function') return Boolean(selector.call(node, index == null ? 0 : index, node));
  if (selector instanceof Selection) return selector.nodes.includes(node);
  if (isNode(selector)) return node === selector;
  if (typeof selector !== 'string' || !selector.trim()) return false;
  if (!isElement(node) || typeof node.matches !== 'function') return false;
  try {
    return Boolean(node.matches(selector));
  } catch {
    return false;
  }
}

function uniqueNodes(values) {
  const out = [];
  const seen = new Set();
  for (const value of values) {
    if (!isNode(value) || seen.has(value)) continue;
    seen.add(value);
    out.push(value);
  }
  return out;
}

function classTokens(node) {
  if (!isElement(node)) return [];
  return String(node.getAttribute('class') || '').split(/\s+/).filter(Boolean);
}

function setClassTokens(node, tokens) {
  if (!isElement(node)) return;
  const value = [...new Set(tokens)].join(' ');
  if (value) node.setAttribute('class', value);
  else node.removeAttribute('class');
}

function dataAttributeName(name) {
  return `data-${String(name).replace(/[A-Z]/g, (char) => `-${char.toLowerCase()}`)}`;
}

function parseDataValue(value) {
  if (typeof value !== 'string') return value;
  const trimmed = value.trim();
  if (trimmed === 'true') return true;
  if (trimmed === 'false') return false;
  if (trimmed === 'null') return null;
  if (/^-?(?:0|[1-9]\d*)(?:\.\d+)?$/.test(trimmed)) return Number(trimmed);
  if (
    (trimmed.startsWith('{') && trimmed.endsWith('}')) ||
    (trimmed.startsWith('[') && trimmed.endsWith(']'))
  ) {
    try {
      return JSON.parse(trimmed);
    } catch {}
  }
  return value;
}

class Selection {
  constructor(nodes, root) {
    this.nodes = uniqueNodes(nodes || []);
    this.root = root || null;
    this.length = this.nodes.length;
    for (let index = 0; index < this.nodes.length; index += 1) this[index] = this.nodes[index];
  }

  get(index) {
    if (index === undefined) return this.nodes.slice();
    const normalized = index < 0 ? this.nodes.length + index : index;
    return this.nodes[normalized];
  }

  toArray() {
    return this.nodes.slice();
  }

  [Symbol.iterator]() {
    return this.nodes[Symbol.iterator]();
  }

  forEach(callback) {
    this.nodes.forEach((node, index) => callback.call(node, node, index));
  }

  each(callback) {
    for (let index = 0; index < this.nodes.length; index += 1) {
      const node = this.nodes[index];
      if (callback.call(node, index, node) === false) break;
    }
    return this;
  }

  map(callback) {
    const values = [];
    for (let index = 0; index < this.nodes.length; index += 1) {
      const node = this.nodes[index];
      const mapped = callback.call(node, index, node);
      if (mapped == null) continue;
      if (Array.isArray(mapped)) values.push(...mapped);
      else values.push(mapped);
    }
    if (values.every(isNode)) return new Selection(values, this.root);
    return values;
  }

  filter(selector) {
    const nodes = [];
    for (let index = 0; index < this.nodes.length; index += 1) {
      const node = this.nodes[index];
      if (matchesSelector(node, selector, index)) nodes.push(node);
    }
    return new Selection(nodes, this.root);
  }

  not(selector) {
    const nodes = [];
    for (let index = 0; index < this.nodes.length; index += 1) {
      const node = this.nodes[index];
      if (!matchesSelector(node, selector, index)) nodes.push(node);
    }
    return new Selection(nodes, this.root);
  }

  has(selector) {
    const nodes = this.nodes.filter((node) => {
      if (!isNode(node) || typeof node.querySelectorAll !== 'function') return false;
      if (isNode(selector) || selector instanceof Selection) {
        const wanted = selector instanceof Selection ? selector.nodes : [selector];
        return wanted.some((candidate) => {
          if (!isNode(candidate) || candidate === node) return false;
          let current = candidate.parentNode;
          while (isNode(current)) {
            if (current === node) return true;
            current = current.parentNode;
          }
          return false;
        });
      }
      if (typeof selector !== 'string') return false;
      try {
        return node.querySelectorAll(selector).length > 0;
      } catch {
        return false;
      }
    });
    return new Selection(nodes, this.root);
  }

  is(selector) {
    return this.nodes.some((node, index) => matchesSelector(node, selector, index));
  }

  eq(index) {
    const node = this.get(index);
    return new Selection(node ? [node] : [], this.root);
  }

  first() {
    return new Selection(this.nodes.length ? [this.nodes[0]] : [], this.root);
  }

  last() {
    return new Selection(this.nodes.length ? [this.nodes[this.nodes.length - 1]] : [], this.root);
  }

  slice(start, end) {
    return new Selection(this.nodes.slice(start, end), this.root);
  }

  add(selector, context) {
    const value = selector === undefined ? [] : toSelection(selector, context, this.root).nodes;
    return new Selection([...this.nodes, ...value], this.root);
  }

  end() {
    return this;
  }

  find(selector) {
    if (selector === undefined || selector === null || selector === '') return new Selection([], this.root);
    const direct = selector instanceof Selection || isNode(selector) || Array.isArray(selector);
    if (direct) {
      const wanted = new Set(toSelection(selector, undefined, this.root).nodes);
      const found = [];
      for (const node of this.nodes) {
        if (typeof node.querySelectorAll !== 'function') continue;
        for (const descendant of node.querySelectorAll('*')) {
          if (wanted.has(descendant)) found.push(descendant);
        }
      }
      return new Selection(found, this.root);
    }
    const found = [];
    for (const node of this.nodes) {
      if (typeof node.querySelectorAll !== 'function') continue;
      try {
        found.push(...node.querySelectorAll(String(selector)));
      } catch {}
    }
    return new Selection(found, this.root);
  }

  children(selector) {
    const nodes = [];
    for (const node of this.nodes) {
      for (const child of node.childNodes || []) {
        if (isElement(child)) nodes.push(child);
      }
    }
    const selected = new Selection(nodes, this.root);
    return selector === undefined ? selected : selected.filter(selector);
  }

  contents() {
    const nodes = [];
    for (const node of this.nodes) {
      for (const child of node.childNodes || []) {
        if (isNode(child)) nodes.push(child);
      }
    }
    return new Selection(nodes, this.root);
  }

  parent(selector) {
    const nodes = this.nodes.map((node) => node.parentNode).filter(isNode);
    const selected = new Selection(nodes, this.root);
    return selector === undefined ? selected : selected.filter(selector);
  }

  parents(selector) {
    const nodes = [];
    for (const node of this.nodes) {
      let current = node.parentNode;
      while (isNode(current)) {
        if (!this.root || current !== this.root) nodes.push(current);
        current = current.parentNode;
      }
    }
    const selected = new Selection(nodes, this.root);
    return selector === undefined ? selected : selected.filter(selector);
  }

  closest(selector) {
    const nodes = [];
    for (const node of this.nodes) {
      if (isElement(node) && typeof node.closest === 'function') {
        try {
          const match = node.closest(String(selector));
          if (match) nodes.push(match);
          continue;
        } catch {}
      }
      let current = isElement(node) ? node : node.parentNode;
      while (isElement(current)) {
        if (matchesSelector(current, selector)) {
          nodes.push(current);
          break;
        }
        current = current.parentNode;
      }
    }
    return new Selection(nodes, this.root);
  }

  next(selector) {
    const nodes = this.nodes.map((node) => node.nextElementSibling).filter(isNode);
    const selected = new Selection(nodes, this.root);
    return selector === undefined ? selected : selected.filter(selector);
  }

  prev(selector) {
    const nodes = this.nodes.map((node) => node.previousElementSibling).filter(isNode);
    const selected = new Selection(nodes, this.root);
    return selector === undefined ? selected : selected.filter(selector);
  }

  nextAll(selector) {
    const nodes = [];
    for (const node of this.nodes) {
      let current = node.nextElementSibling;
      while (isNode(current)) {
        nodes.push(current);
        current = current.nextElementSibling;
      }
    }
    const selected = new Selection(nodes, this.root);
    return selector === undefined ? selected : selected.filter(selector);
  }

  prevAll(selector) {
    const nodes = [];
    for (const node of this.nodes) {
      let current = node.previousElementSibling;
      while (isNode(current)) {
        nodes.push(current);
        current = current.previousElementSibling;
      }
    }
    const selected = new Selection(nodes, this.root);
    return selector === undefined ? selected : selected.filter(selector);
  }

  siblings(selector) {
    const nodes = [];
    for (const node of this.nodes) {
      const parent = node.parentNode;
      if (!parent) continue;
      for (const child of parent.childNodes || []) {
        if (isElement(child) && child !== node) nodes.push(child);
      }
    }
    const selected = new Selection(nodes, this.root);
    return selector === undefined ? selected : selected.filter(selector);
  }

  index(selector) {
    const node = this.nodes[0];
    if (!node) return -1;
    if (selector !== undefined) {
      const wanted = toSelection(selector, undefined, this.root).nodes[0];
      return wanted ? this.nodes.indexOf(wanted) : -1;
    }
    const siblings = node.parentNode && node.parentNode.childNodes ? node.parentNode.childNodes : [];
    return siblings.indexOf(node);
  }

  attr(name, value) {
    if (name === undefined) return undefined;
    if (name && typeof name === 'object') {
      for (const [key, entry] of Object.entries(name)) this.attr(key, entry);
      return this;
    }
    if (value === undefined) {
      const node = this.nodes[0];
      if (!isElement(node)) return undefined;
      const result = node.getAttribute(String(name));
      return result == null ? undefined : result;
    }
    for (const node of this.nodes) {
      if (!isElement(node)) continue;
      if (value === null) node.removeAttribute(String(name));
      else node.setAttribute(String(name), String(value));
    }
    return this;
  }

  removeAttr(name) {
    const names = String(name).split(/\s+/).filter(Boolean);
    for (const node of this.nodes) {
      if (!isElement(node)) continue;
      for (const entry of names) node.removeAttribute(entry);
    }
    return this;
  }

  prop(name, value) {
    if (value !== undefined) {
      for (const node of this.nodes) {
        if (!isElement(node)) continue;
        if (name === 'checked' || name === 'selected' || name === 'disabled' || name === 'readonly') {
          if (value) node.setAttribute(name, '');
          else node.removeAttribute(name);
        } else {
          node.setAttribute(String(name), String(value));
        }
      }
      return this;
    }
    const node = this.nodes[0];
    if (!isElement(node)) return undefined;
    if (name === 'tagName' || name === 'nodeName') return String(node.tagName || '').toUpperCase();
    if (name === 'innerHTML') return node.innerHTML;
    if (name === 'outerHTML') return node.outerHTML;
    if (name === 'textContent') return textOf(node);
    if (name === 'checked' || name === 'selected' || name === 'disabled' || name === 'readonly') {
      return node.hasAttribute(name);
    }
    if (name === 'value') return this.val();
    return this.attr(name);
  }

  data(name, value) {
    if (name === undefined) {
      const node = this.nodes[0];
      if (!isElement(node)) return {};
      const result = {};
      for (const [key, entry] of Object.entries(node.attributes || {})) {
        if (!key.startsWith('data-')) continue;
        const camel = key.slice(5).replace(/-([a-z])/g, (_, char) => char.toUpperCase());
        result[camel] = parseDataValue(entry);
      }
      return result;
    }
    if (name && typeof name === 'object') {
      for (const [key, entry] of Object.entries(name)) this.data(key, entry);
      return this;
    }
    const key = dataAttributeName(name);
    if (value === undefined) {
      const result = this.attr(key);
      return result === undefined ? undefined : parseDataValue(result);
    }
    return this.attr(key, value);
  }

  val(value) {
    if (value !== undefined) return this.attr('value', value);
    const node = this.nodes[0];
    if (!isElement(node)) return undefined;
    const tag = String(node.tagName || '').toUpperCase();
    if (tag === 'SELECT') {
      const options = node.querySelectorAll('option');
      const selected = options.find((option) => option.hasAttribute('selected')) || options[0];
      return selected ? selected.getAttribute('value') != null ? selected.getAttribute('value') : textOf(selected) : undefined;
    }
    if (tag === 'TEXTAREA') return textOf(node);
    return node.getAttribute('value') != null ? node.getAttribute('value') : '';
  }

  text(value) {
    if (value === undefined) return this.nodes.map(textOf).join('');
    for (const node of this.nodes) {
      if (!isElement(node)) continue;
      node.set_content(escapeHtml(value));
    }
    return this;
  }

  html(value) {
    if (value === undefined) {
      const node = this.nodes[0];
      if (!node) return null;
      if (typeof node.innerHTML === 'string') return node.innerHTML;
      return textOf(node);
    }
    for (const node of this.nodes) {
      if (!isElement(node)) continue;
      if (this.root && node === this.root) node.set_content(String(value));
      else node.innerHTML = String(value);
    }
    return this;
  }

  outerHTML() {
    const node = this.nodes[0];
    if (!node) return undefined;
    return typeof node.outerHTML === 'string' ? node.outerHTML : textOf(node);
  }

  serialize() {
    return this.outerHTML() || '';
  }

  toString() {
    return this.nodes.map((node) => (typeof node.outerHTML === 'string' ? node.outerHTML : textOf(node))).join('');
  }

  addClass(value) {
    const additions = String(value).split(/\s+/).filter(Boolean);
    for (const node of this.nodes) {
      if (!isElement(node)) continue;
      setClassTokens(node, [...classTokens(node), ...additions]);
    }
    return this;
  }

  removeClass(value) {
    const removals = new Set(String(value).split(/\s+/).filter(Boolean));
    for (const node of this.nodes) {
      if (!isElement(node)) continue;
      setClassTokens(node, classTokens(node).filter((token) => !removals.has(token)));
    }
    return this;
  }

  toggleClass(value, force) {
    const tokens = String(value).split(/\s+/).filter(Boolean);
    for (const node of this.nodes) {
      if (!isElement(node)) continue;
      const current = classTokens(node);
      for (const token of tokens) {
        const present = current.includes(token);
        const shouldAdd = force === undefined ? !present : Boolean(force);
        if (shouldAdd && !present) current.push(token);
        if (!shouldAdd && present) current.splice(current.indexOf(token), 1);
      }
      setClassTokens(node, current);
    }
    return this;
  }

  hasClass(value) {
    const wanted = String(value).trim();
    return this.nodes.some((node) => classTokens(node).includes(wanted));
  }

  css(name, value) {
    if (name && typeof name === 'object') {
      for (const [key, entry] of Object.entries(name)) this.css(key, entry);
      return this;
    }
    const readStyle = (node) => {
      const style = {};
      for (const part of String(node.getAttribute('style') || '').split(';')) {
        const index = part.indexOf(':');
        if (index < 0) continue;
        style[part.slice(0, index).trim().toLowerCase()] = part.slice(index + 1).trim();
      }
      return style;
    };
    if (value === undefined) {
      const node = this.nodes[0];
      if (!isElement(node)) return undefined;
      return readStyle(node)[String(name).toLowerCase()];
    }
    for (const node of this.nodes) {
      if (!isElement(node)) continue;
      const style = readStyle(node);
      style[String(name).toLowerCase()] = String(value);
      const serialized = Object.entries(style).map(([key, entry]) => `${key}: ${entry}`).join('; ');
      if (serialized) node.setAttribute('style', `${serialized};`);
      else node.removeAttribute('style');
    }
    return this;
  }

  append(...contents) {
    for (const node of this.nodes) {
      if (!isElement(node)) continue;
      for (const content of contents) insertContent(node, 'append', content);
    }
    return this;
  }

  prepend(...contents) {
    for (const node of this.nodes) {
      if (!isElement(node)) continue;
      for (const content of contents) insertContent(node, 'prepend', content);
    }
    return this;
  }

  before(...contents) {
    for (const node of this.nodes) {
      if (!isNode(node) || !node.parentNode) continue;
      for (const content of contents) insertContent(node, 'before', content);
    }
    return this;
  }

  after(...contents) {
    for (const node of this.nodes) {
      if (!isNode(node) || !node.parentNode) continue;
      for (const content of contents) insertContent(node, 'after', content);
    }
    return this;
  }

  remove(selector) {
    for (const node of this.nodes) {
      if (selector !== undefined && !matchesSelector(node, selector)) continue;
      const parent = node.parentNode;
      if (!parent || typeof parent.removeChild !== 'function') continue;
      parent.removeChild(node);
    }
    return this;
  }

  empty() {
    for (const node of this.nodes) {
      if (!isNode(node)) continue;
      for (const child of (node.childNodes || []).slice()) {
        if (typeof node.removeChild === 'function') node.removeChild(child);
      }
    }
    return this;
  }

  replaceWith(...contents) {
    for (const node of this.nodes) {
      if (!isNode(node) || !node.parentNode) continue;
      const replacements = contents.flatMap(contentNodes);
      if (!replacements.length) continue;
      const first = replacements[0];
      node.replaceWith(typeof first.clone === 'function' ? first.clone() : first);
      for (const replacement of replacements.slice(1)) {
        insertContent(node, 'after', replacement);
      }
    }
    return this;
  }

  wrap(wrapperHtml) {
    for (const node of this.nodes) {
      if (!isNode(node) || !node.parentNode) continue;
      const wrapperRoot = parseHtml(String(wrapperHtml));
      const wrapper = wrapperRoot.firstElementChild;
      if (!wrapper) continue;
      const copy = typeof wrapper.clone === 'function' ? wrapper.clone() : wrapper;
      node.replaceWith(copy);
      let deepest = copy;
      while (deepest.firstElementChild) deepest = deepest.firstElementChild;
      deepest.append(node);
    }
    return this;
  }

  clone() {
    return new Selection(
      this.nodes.map((node) => (typeof node.clone === 'function' ? node.clone() : node)),
      this.root,
    );
  }
}

function insertContent(target, method, content) {
  if (content == null || content === false) return;
  if (typeof target[method] !== 'function') return;
  // node-html-parser parses string arguments but does not refresh its query
  // indexes for those inserted nodes. Insert already-parsed nodes instead.
  for (const node of contentNodes(content)) {
    target[method](typeof node.clone === 'function' ? node.clone() : node);
  }
}

function toSelection(value, context, root) {
  if (value instanceof Selection) return value;
  if (Array.isArray(value)) return new Selection(value.filter(isNode), root);
  if (isNode(value)) return new Selection([value], root);
  if (typeof value === 'string') {
    const trimmed = value.trim();
    if (trimmed.startsWith('<')) return new Selection(topLevelNodes(parseHtml(trimmed)), root);
    if (context !== undefined && context !== null) return toSelection(context, undefined, root).find(value);
    if (root && typeof root.querySelectorAll === 'function') {
      try {
        return new Selection(root.querySelectorAll(value), root);
      } catch {
        return new Selection([], root);
      }
    }
    return new Selection([], root);
  }
  return new Selection([], root);
}

function makeApi(root) {
  const api = function cheerio(selector, context) {
    if (selector === undefined || selector === null || selector === '') return new Selection([], root);
    if (selector instanceof Selection) return selector;
    if (typeof selector === 'string' && context === undefined) {
      const trimmed = selector.trim();
      if (trimmed.startsWith('<')) return new Selection(topLevelNodes(parseHtml(trimmed)), root);
    }
    return toSelection(selector, context, root);
  };
  api.root = () => new Selection([root], root);
  api.html = (selector) => {
    if (selector === undefined) return root.innerHTML;
    if (selector instanceof Selection) return selector.toString();
    return api(selector).toString();
  };
  api.text = (selector) => api(selector === undefined ? '*' : selector).text();
  api.parseHTML = (html) => topLevelNodes(parseHtml(html));
  api.contains = (container, contained) => {
    const outer = isNode(container) ? container : toSelection(container, undefined, root).nodes[0];
    const inner = isNode(contained) ? contained : toSelection(contained, undefined, root).nodes[0];
    if (!outer || !inner) return false;
    if (outer === inner) return true;
    let current = inner.parentNode;
    while (isNode(current)) {
      if (current === outer) return true;
      current = current.parentNode;
    }
    return false;
  };
  api.merge = (first, second) => new Selection([...(first || []), ...(second || [])], root);
  api._root = root;
  return api;
}

function load(html, options) {
  const source = typeof html === 'string' || Buffer.isBuffer(html) ? html.toString() : '';
  return makeApi(parseHtml(source));
}

module.exports = {
  load,
  default: { load },
};
