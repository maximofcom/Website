/* Language registry and navigation. */
(function () {
  'use strict';

  var LANGS = [
  {
    "code": "en",
    "name": "🇬🇧 English",
    "dir": ""
  },
  {
    "code": "ru",
    "name": "🇷🇺 Русский",
    "dir": "ru/"
  },
  {
    "code": "es",
    "name": "🇪🇸 Español",
    "dir": "es/"
  },
  {
    "code": "fr",
    "name": "🇫🇷 Français",
    "dir": "fr/"
  },
  {
    "code": "zh-CN",
    "name": "简体中文",
    "dir": "zh-CN/"
  },
  {
    "code": "zh-TW",
    "name": "中文（繁體）",
    "dir": "zh-TW/"
  },
  {
    "code": "hi",
    "name": "हिंदी",
    "dir": "hi/"
  },
  {
    "code": "ar",
    "name": "عربي",
    "dir": "ar/"
  },
  {
    "code": "bn",
    "name": "বাংলা",
    "dir": "bn/"
  },
  {
    "code": "pt",
    "name": "Português",
    "dir": "pt/"
  },
  {
    "code": "id",
    "name": "Indonesia",
    "dir": "id/"
  },
  {
    "code": "ur",
    "name": "اردو",
    "dir": "ur/"
  },
  {
    "code": "de",
    "name": "Deutsch",
    "dir": "de/"
  },
  {
    "code": "ja",
    "name": "日本語",
    "dir": "ja/"
  },
  {
    "code": "mr",
    "name": "मराठी",
    "dir": "mr/"
  },
  {
    "code": "vi",
    "name": "Tiếng Việt",
    "dir": "vi/"
  },
  {
    "code": "te",
    "name": "తెలుగు",
    "dir": "te/"
  },
  {
    "code": "sw",
    "name": "kiswahili",
    "dir": "sw/"
  },
  {
    "code": "ha",
    "name": "Hausa",
    "dir": "ha/"
  },
  {
    "code": "tr",
    "name": "Türkçe",
    "dir": "tr/"
  },
  {
    "code": "pa-Arab",
    "name": "لیندی پنجابی (شاہ مکھ)",
    "dir": "pa-Arab/"
  },
  {
    "code": "tl",
    "name": "Tagalog (Filipino)",
    "dir": "tl/"
  },
  {
    "code": "ta",
    "name": "தமிழ்",
    "dir": "ta/"
  },
  {
    "code": "yue",
    "name": "廣東話 ( 越 )",
    "dir": "yue/"
  },
  {
    "code": "fa",
    "name": "فارسی (فارسی)",
    "dir": "fa/"
  },
  {
    "code": "ko",
    "name": "한국인",
    "dir": "ko/"
  },
  {
    "code": "am",
    "name": "አማርኛ",
    "dir": "am/"
  },
  {
    "code": "th",
    "name": "แบบไทย",
    "dir": "th/"
  },
  {
    "code": "jv",
    "name": "basa jawa",
    "dir": "jv/"
  },
  {
    "code": "it",
    "name": "Italiano",
    "dir": "it/"
  },
  {
    "code": "gu",
    "name": "ગુજરાતી",
    "dir": "gu/"
  },
  {
    "code": "kn",
    "name": "ಕನ್ನಡ",
    "dir": "kn/"
  },
  {
    "code": "yo",
    "name": "Yoruba",
    "dir": "yo/"
  },
  {
    "code": "bho",
    "name": "भोजपुरी",
    "dir": "bho/"
  },
  {
    "code": "pl",
    "name": "Polski",
    "dir": "pl/"
  },
  {
    "code": "my",
    "name": "မြန်မာ",
    "dir": "my/"
  },
  {
    "code": "ml",
    "name": "മലയാളം",
    "dir": "ml/"
  },
  {
    "code": "or",
    "name": "ଓଡିଆ (ଓଡିଆ)",
    "dir": "or/"
  },
  {
    "code": "om",
    "name": "Afaan Oromoo",
    "dir": "om/"
  },
  {
    "code": "mai",
    "name": "मैथिली",
    "dir": "mai/"
  },
  {
    "code": "pa",
    "name": "ਪੂਰਬੀ ਪੰਜਾਬੀ (ਗੁਰਮੁਖੀ)",
    "dir": "pa/"
  },
  {
    "code": "su",
    "name": "basa Sunda",
    "dir": "su/"
  },
  {
    "code": "sd",
    "name": "سنڌي",
    "dir": "sd/"
  },
  {
    "code": "uz",
    "name": "o'zbek",
    "dir": "uz/"
  },
  {
    "code": "ig",
    "name": "Igbo",
    "dir": "ig/"
  },
  {
    "code": "az",
    "name": "Azərbaycan",
    "dir": "az/"
  },
  {
    "code": "ne",
    "name": "नेपाली",
    "dir": "ne/"
  },
  {
    "code": "nl",
    "name": "Nederlands",
    "dir": "nl/"
  },
  {
    "code": "ro",
    "name": "română",
    "dir": "ro/"
  },
  {
    "code": "as",
    "name": "অসমীয়া",
    "dir": "as/"
  },
  {
    "code": "ps",
    "name": "پښتو",
    "dir": "ps/"
  },
  {
    "code": "so",
    "name": "Soomaali",
    "dir": "so/"
  },
  {
    "code": "ceb",
    "name": "Cebuano",
    "dir": "ceb/"
  },
  {
    "code": "hr",
    "name": "hrvatski",
    "dir": "hr/"
  },
  {
    "code": "bs",
    "name": "bosanski",
    "dir": "bs/"
  },
  {
    "code": "ms",
    "name": "Melayu",
    "dir": "ms/"
  },
  {
    "code": "km",
    "name": "ខ្មែរ",
    "dir": "km/"
  },
  {
    "code": "si",
    "name": "සිංහල",
    "dir": "si/"
  },
  {
    "code": "mg",
    "name": "Malagasy",
    "dir": "mg/"
  },
  {
    "code": "ku",
    "name": "Kurmancî (Kurdiya bakur)",
    "dir": "ku/"
  },
  {
    "code": "zu",
    "name": "Zulu",
    "dir": "zu/"
  },
  {
    "code": "hu",
    "name": "magyar",
    "dir": "hu/"
  },
  {
    "code": "ny",
    "name": "Chichewa (nyanja)",
    "dir": "ny/"
  },
  {
    "code": "rw",
    "name": "Kinyarwanda",
    "dir": "rw/"
  },
  {
    "code": "ht",
    "name": "Kreyòl ayisyen",
    "dir": "ht/"
  },
  {
    "code": "ak",
    "name": "Akan (Twi) .",
    "dir": "ak/"
  },
  {
    "code": "xh",
    "name": "Scythe",
    "dir": "xh/"
  },
  {
    "code": "hil",
    "name": "Hiligaynon",
    "dir": "hil/"
  },
  {
    "code": "af",
    "name": "Afrikaans",
    "dir": "af/"
  },
  {
    "code": "nso",
    "name": "Sesotho sa Leboa (Sepedi) .",
    "dir": "nso/"
  },
  {
    "code": "st",
    "name": "Sesotho (Southern Sotho)",
    "dir": "st/"
  },
  {
    "code": "he",
    "name": "עִברִית",
    "dir": "he/"
  },
  {
    "code": "ti",
    "name": "ትግሪኛ",
    "dir": "ti/"
  },
  {
    "code": "da",
    "name": "dansk",
    "dir": "da/"
  },
  {
    "code": "fi",
    "name": "suomalainen",
    "dir": "fi/"
  },
  {
    "code": "sk",
    "name": "slovenský",
    "dir": "sk/"
  },
  {
    "code": "no",
    "name": "norsk",
    "dir": "no/"
  },
  {
    "code": "tk",
    "name": "Türkmenler",
    "dir": "tk/"
  },
  {
    "code": "ts",
    "name": "Tsonga",
    "dir": "ts/"
  },
  {
    "code": "lg",
    "name": "Oluganda",
    "dir": "lg/"
  },
  {
    "code": "gn",
    "name": "guarani",
    "dir": "gn/"
  },
  {
    "code": "lo",
    "name": "ຄົນລາວ",
    "dir": "lo/"
  }
];
  var DEFAULT_LANGUAGE = 'en';

  window.SITE_LANGS = LANGS;

  var current = (document.documentElement.getAttribute('lang') || DEFAULT_LANGUAGE).toLowerCase().split('-')[0];
  var byCode = {};
  LANGS.forEach(function (lang) { byCode[lang.code] = lang; });

  function storageGet(key) { try { return window.localStorage.getItem(key); } catch (e) { return null; } }
  function storageSet(key, value) { try { window.localStorage.setItem(key, value); } catch (e) {} }

  function siteRoot() {
    var script = document.currentScript;
    if (script && script.src) return new URL('../../', script.src).href;
    return new URL('./', window.location.href).href;
  }
  window.SITE_ROOT = siteRoot();

  function browserLanguage() {
    var list = (navigator.languages && navigator.languages.length) ? navigator.languages : [navigator.language || ''];
    for (var i = 0; i < list.length; i++) {
      var base = String(list[i]).toLowerCase().split('-')[0];
      if (byCode[base]) return base;
    }
    return '';
  }

  function langUrl(code) { var dir = byCode[code].dir; return dir ? new URL(dir, window.SITE_ROOT).href : window.SITE_ROOT; }
  function isRootPage() {
    try {
      var rootPath = new URL(window.SITE_ROOT).pathname;
      var path = window.location.pathname;
      return path === rootPath || path === rootPath + 'index.html';
    } catch (error) { return false; }
  }

  var explicit = false;
  try {
    var params = new URLSearchParams(window.location.search);
    var forced = (params.get('lang') || '').toLowerCase();
    if (forced && byCode[forced]) {
      explicit = true;
      storageSet('site-lang', forced);
      if (forced !== current) { window.location.replace(langUrl(forced)); return; }
      params.delete('lang');
      var query = params.toString();
      var clean = window.location.pathname + (query ? '?' + query : '') + window.location.hash;
      try { window.history.replaceState(null, '', clean); } catch (error) {}
    }
  } catch (error) {}

  if (!explicit) {
    var stored = storageGet('site-lang');
    if (stored && byCode[stored] && stored !== current && isRootPage()) { window.location.replace(langUrl(stored)); return; }
    if (!stored && isRootPage() && current === DEFAULT_LANGUAGE) {
      var preferred = browserLanguage();
      if (preferred === 'ru') { storageSet('site-lang', preferred); window.location.replace(langUrl(preferred)); return; }
    }
  }

  function init() {
    var selects = document.querySelectorAll('.js-lang-select');
    Array.prototype.forEach.call(selects, function (select) {
      while (select.firstChild) select.removeChild(select.firstChild);
      LANGS.forEach(function (lang) {
        var option = document.createElement('option');
        option.value = lang.code;
        option.textContent = lang.name;
        if (lang.code === current) option.selected = true;
        select.appendChild(option);
      });
      select.addEventListener('change', function () {
        var code = select.value;
        if (!byCode[code]) return;
        storageSet('site-lang', code);
        if (code === current) return;
        window.location.href = langUrl(code);
      });
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
