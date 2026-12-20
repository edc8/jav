# -*- coding: utf-8 -*-
# Pornhub TVBox / OK影视 点播源
# 纯标准库，不依赖 requests / 线程 / 第三方模块
#
# 免翻说明：
#   把下面 RELAY 填成你自己的中转地址（见 worker.js，Cloudflare 免费部署），
#   源里所有请求和视频流都会走中转，盒子不需要翻墙。
#   如果盒子本身已有全局代理，RELAY 留空即可直连。

RELAY = "https://hex0.cc.cd"                       # 例：https://ph-relay.xxx.workers.dev
HOSTS = ["https://cn.pornhub.com", "https://www.pornhub.com"]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
COOKIE = "age_verified=1; accessAgeDisclaimerPH=1; platform=pc"
TIMEOUT = 8
CACHE_TTL = 240

import re
import json
import time
import gzip
import html as _html
import urllib.parse
import urllib.request
import urllib.error

# OK影视 插件基类（必须有）：App 里由 base.spider 提供
try:
    from base.spider import Spider
except Exception:          # 本地直跑自测时兜底
    class Spider(object):
        def init(self, extend=""):
            return

_CACHE = {}
_UA_BAD = set()


# ---------------------------------------------------------------- 网络

def _wrap(url):
    if not url:
        return ""
    if url.startswith("//"):
        url = "https:" + url
    if RELAY:
        return RELAY.rstrip("/") + "/?u=" + urllib.parse.quote(url, safe="")
    return url


def _http(url, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
        "Cookie": COOKIE,
        "Referer": HOSTS[0] + "/",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        enc = r.headers.get("Content-Encoding", "")
    if enc == "gzip":
        raw = gzip.decompress(raw)
    return raw.decode("utf-8", "ignore")


def fetch(path, timeout=TIMEOUT, use_cache=True):
    """path: 相对路径  或  完整 url。自动换域名 + 缓存。"""
    now = time.time()
    if use_cache:
        c = _CACHE.get(path)
        if c and now - c[0] < CACHE_TTL:
            return c[1]

    if path.startswith("http://") or path.startswith("https://"):
        urls = [path]
        # 同一路径换主站域名再试一次
        m = re.match(r"https://[^/]+(/.*)$", path)
        if m:
            for h in HOSTS:
                u = h + m.group(1)
                if u not in urls:
                    urls.append(u)
    else:
        urls = [h + path for h in HOSTS]

    last = None
    for u in urls:
        try:
            t = _http(_wrap(u), timeout)
            if t and len(t) > 200:
                _CACHE[path] = (time.time(), t)
                return t
        except Exception as e:
            last = e
    if last:
        raise last
    raise Exception("empty response")


# ---------------------------------------------------------------- 工具

def _u(s):
    return _html.unescape(s or "").strip()


def _meta(h, prop):
    for pat in (
        r'<meta[^>]+property="%s"[^>]+content="([^"]*)"',
        r'<meta[^>]+content="([^"]*)"[^>]+property="%s"',
        r'<meta[^>]+name="%s"[^>]+content="([^"]*)"',
        r'<meta[^>]+content="([^"]*)"[^>]+name="%s"',
    ):
        m = re.search(pat % re.escape(prop), h)
        if m:
            return _u(m.group(1))
    return ""


def _clean_name(n):
    n = re.sub(r"\s+", " ", (n or "")).strip()
    n = re.sub(r"[\s,]*\d[\d,\s]*(视频|Videos?|個|个)?\s*$", "", n, flags=re.I).strip()
    return n


ITEM_RE = re.compile(r'<li\b[^>]*?data-video-id="\d+"[^>]*>', re.S)


def parse_list(h):
    # 只取主列表区域，避开侧边栏推荐
    start = 0
    for marker in ('id="videoCategory"', 'id="videoSearchResult"',
                   'id="videoSectionUser"', 'id="relatedVideoSection"'):
        i = h.find(marker)
        if i > 0:
            start = i
            break
    if start:
        end = h.find('id="bottomVideos"', start)
        if end == -1:
            end = h.find('<div class="pagination', start)
        if end == -1:
            end = len(h)
        h = h[start:end]

    ms = list(ITEM_RE.finditer(h))
    out = []
    seen = set()
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else min(len(h), m.end() + 3000)
        body = h[m.end():end]
        tag = m.group(0)

        vk = ""
        mm = re.search(r'data-video-vkey="([0-9a-zA-Z]+)"', tag)
        if mm:
            vk = mm.group(1)
        if not vk:
            mm = re.search(r'viewkey=([0-9a-zA-Z]+)', body)
            if mm:
                vk = mm.group(1)
        if not vk or vk in seen:
            continue

        title = ""
        for pat in (r'title="([^"]{2,220})"', r'alt="([^"]{2,220})"'):
            mm = re.search(pat, body)
            if mm:
                title = _u(mm.group(1))
                if len(title) > 1:
                    break

        pic = ""
        mm = re.search(
            r'(?:data-mediumthumb|data-src|data-image|src)="(https?://[^"]*(?:phncdn|pornhub)[^"]*)"',
            body)
        if mm:
            pic = _u(mm.group(1))

        dur = ""
        mm = re.search(r'class="duration"[^>]*>([0-9:]{3,12})<', body)
        if mm:
            dur = mm.group(1)

        seen.add(vk)
        out.append({
            "vod_id": vk,
            "vod_name": title or vk,
            "vod_pic": _wrap(pic),
            "vod_remarks": dur,
        })
    return out


# ---------------------------------------------------------------- 分类

SORTS = [
    {"n": "最热", "v": "ht"},
    {"n": "最新", "v": "mr"},
    {"n": "本月最热", "v": "ht2"},
]

_FALLBACK_CATS = [
    ("8", "巨乳"), ("7", "巨屌"), ("15", "内射中出"), ("22", "手淫"), ("28", "熟女"),
    ("27", "女同"), ("65", "3P"), ("29", "辣妈"), ("111", "日本人"), ("24", "公众野战"),
    ("69", "潮吹"), ("10", "捆绑"), ("86", "卡通"), ("35", "爆菊"), ("17", "黑人女"),
    ("181", "老少欢"), ("80", "轮交"),
]


def get_categories():
    cats = [("hot", "🔥 热门"), ("new", "🆕 最新")]
    try:
        h = fetch("/categories")
    except Exception:
        h = ""
    seen = set(c[0] for c in cats)
    if h:
        for m in re.finditer(r'<a\b[^>]*href="/video\?c=(\d+)"[^>]*>', h):
            cid = m.group(1)
            attrs = m.group(0)
            mm = re.search(r'alt="([^"]{1,30})"', attrs)
            name = _u(mm.group(1)) if mm else ""
            if not name:
                body = h[m.end():m.end() + 400]
                mm = (re.search(r'<strong>\s*([^<]{1,30})\s*</strong>', body) or
                      re.search(r'<span[^>]*>\s*([^<]{1,30})\s*<', body))
                name = _u(mm.group(1)) if mm else ""
            name = _clean_name(name)
            if not name or len(name) > 20 or cid in seen:
                continue
            seen.add(cid)
            cats.append((cid, name))
    if len(cats) < 8:
        for cid, name in _FALLBACK_CATS:
            if cid not in seen:
                seen.add(cid)
                cats.append((cid, name))
    return cats


# ---------------------------------------------------------------- Spider

class Spider(Spider):
    api = "csp_Pornhub"

    def getName(self):
        return "Pornhub"

    def init(self, extend=""):
        try:
            super().init(extend)
        except Exception:
            pass
        # extend 可以直接填中继地址（https://xxx.workers.dev），也可以填 {"relay": "..."}
        ext = (extend or "").strip()
        if ext:
            try:
                obj = json.loads(ext)
                if isinstance(obj, dict) and obj.get("relay"):
                    globals()["RELAY"] = str(obj["relay"]).strip().rstrip("/")
            except Exception:
                if ext.startswith("http"):
                    globals()["RELAY"] = ext.rstrip("/")
        return

    def homeContent(self, filter):
        try:
            cats = get_categories()
        except Exception:
            cats = _FALLBACK_CATS[:]
        classes = [{"type_id": tid, "type_name": name} for tid, name in cats]
        flt = {}
        for tid, _ in cats:
            flt[tid] = [{"key": "o", "name": "排序", "value": SORTS}]
        return {"class": classes, "filters": flt}

    def homeVideoContent(self):
        try:
            h = fetch("/video?o=ht")
            return {"list": parse_list(h)}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        extend = extend or {}
        o = ""
        if isinstance(extend, dict):
            o = extend.get("o") or ""
        elif isinstance(extend, str) and extend:
            mm = re.search(r'o\"?\s*[:=]\s*\"?(\w+)', extend)
            if mm:
                o = mm.group(1)
            elif re.fullmatch(r'\w+', extend):
                o = extend
        if o == "ht2":
            o, extra = "ht", "&t=m"
        else:
            extra = ""
        tid = str(tid)
        try:
            if tid == "hot":
                path = "/video?o=%s%s&page=%d" % (o or "ht", extra, pg)
            elif tid == "new":
                path = "/video?o=%s%s&page=%d" % (o or "mr", extra, pg)
            else:
                path = "/video?c=%s&o=%s%s&page=%d" % (tid, o or "ht", extra, pg)
            h = fetch(path)
            lst = parse_list(h)
        except Exception:
            lst = []
        return {
            "list": lst,
            "page": pg,
            "pagecount": 999,
            "limit": len(lst),
            "total": 999999,
        }

    def detailContent(self, ids):
        try:
            return self._detail(ids)
        except Exception:
            key = ids[0] if isinstance(ids, (list, tuple)) and ids else str(ids or "")
            return {"list": [{
                "vod_id": key, "vod_name": str(key), "vod_pic": "",
                "vod_content": "", "vod_play_from": "无", "vod_play_url": "无$",
            }]}

    def _detail(self, ids):
        if isinstance(ids, (list, tuple)):
            key = ids[0] if ids else ""
        else:
            key = str(ids or "")
        key = key.split("/")[-1].split("=")[-1]
        try:
            h = fetch("/view_video.php?viewkey=" + key)
        except Exception:
            h = ""

        title = _meta(h, "og:title") or key
        pic = _meta(h, "og:image")
        desc = _meta(h, "og:description") or _meta(h, "description")
        desc = re.sub(r"^上Pornhub\.com观看性爱视频：", "", desc).strip()
        dur = _meta(h, "video:duration")
        remark = ""
        if dur.isdigit():
            s = int(dur)
            remark = "%d 分钟" % max(1, s // 60)

        actor = ""
        mm = re.search(r'<div class="video-detailed-info[^"]*">(.{0,40000}?)</div>\s*</div>', h, re.S)
        block = mm.group(1) if mm else ""
        if block:
            names = []
            for a in re.finditer(r'href="/(?:pornstar|model)/([^"/]+)"[^>]*>([^<]{1,50})<', block):
                n = _u(a.group(2))
                if n and n not in names:
                    names.append(n)
            actor = ",".join(names[:6])

        # 播放地址
        hls = []
        mp4 = []
        i = h.find('"mediaDefinitions":[')
        if i > 0:
            s = h[i + len('"mediaDefinitions":'):]
            depth = 0
            end = -1
            in_str = False
            esc = False
            for j, ch in enumerate(s):
                if in_str:
                    if esc:
                        esc = False
                    elif ch == "\\":
                        esc = True
                    elif ch == '"':
                        in_str = False
                    continue
                if ch == '"':
                    in_str = True
                elif ch == "[":
                    depth += 1
                elif ch == "]":
                    depth -= 1
                    if depth == 0:
                        end = j + 1
                        break
            if end > 0:
                try:
                    arr = json.loads(s[:end])
                except Exception:
                    arr = []
                for d in arr:
                    url = _u(d.get("videoUrl", ""))
                    if not url:
                        continue
                    fmt = (d.get("format") or "").lower()
                    if fmt == "hls" or ".m3u8" in url:
                        q = str(d.get("quality") or d.get("height") or "")
                        label = (q + "P") if q.isdigit() else (q or "HLS")
                        hls.append((int(q) if q.isdigit() else 0, label, url))
                    elif fmt == "mp4" or ".mp4" in url or "get_media" in url:
                        mp4.append(url)

        hls.sort(key=lambda x: -x[0])
        used = set()
        eps = []
        for q, label, url in hls:
            if url in used:
                continue
            used.add(url)
            eps.append("%s$%s" % (label, _wrap(url)))

        froms = []
        play_urls = []
        if eps:
            froms.append("HLS")
            play_urls.append("#".join(eps))
        if mp4:
            froms.append("MP4")
            play_urls.append("高清$" + _wrap(mp4[0]))

        if not froms:
            froms = ["无"]
            play_urls = ["无$"]

        vod = {
            "vod_id": key,
            "vod_name": title,
            "vod_pic": _wrap(pic),
            "vod_actor": actor,
            "vod_remarks": remark,
            "vod_duration": remark,
            "vod_content": desc,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(play_urls),
        }
        return {"list": [vod]}

    def searchContent(self, key, quick, pg=1):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        kw = urllib.parse.quote(str(key or "").strip())
        try:
            h = fetch("/video/search?search=%s&page=%d" % (kw, pg))
            lst = parse_list(h)
        except Exception:
            lst = []
        return {"list": lst, "page": pg, "pagecount": 999, "limit": len(lst), "total": 999999}

    def playerContent(self, flag, id, vipFlags):
        url = id or ""
        if url and not url.startswith("http"):
            url = "https://" + url.lstrip("/")
        if RELAY and "://" in url and "/?u=" not in url:
            url = _wrap(url)
        return {
            "parse": 0,
            "playUrl": "",
            "url": url,
            "header": {
                "User-Agent": UA,
                "Referer": HOSTS[0] + "/",
                "Cookie": COOKIE,
            },
        }

    def localProxy(self, param):
        return [404, "text/plain", ""]
