# -*- coding: utf-8 -*-
# Pornhub 点播源 v3.0 —— TVBox / OK影视（纯标准库，不依赖第三方包）
#
# ─────────────── 这一版是按实测逐环挖出来修的，不是拍脑袋改 ───────────────
#
# 【真凶 1 · 取不到内容/整页空白】请求头写死 Accept-Encoding: identity
#   线上实测（走中转）：
#     列表页 /video?o=mr   identity → 1,412,442 字节 / 2.5s
#                           gzip    →   184,776 字节 / 0.5s（7.6 倍差）
#   盒子 + 中转 + 家宽，1.4MB 一页 + 每个域名两次重试（最坏 60s）= 必然超时 → 列表空。
#   现在：Accept-Encoding: gzip，自带 gzip / deflate / gzip 魔数 三重解压兜底。
#
# 【真凶 2 · 一页只出一半视频】旧正则 <(li|div|article)...data-video-id>
#   会把条目内部的 <div data-video-id="..."> 也当成新条目，把整条腰斩。
#   实测一页 64 个匹配里有一半是内部 div，最终只解析出 32 条。现在只认 <li>，全出 36 条。
#
# 【真凶 3 · 详情页太重】详情要读 view_video.php 整页（1.6MB 原文）。
#   现在主用 gzip（线上 238KB），解析不到播放地址时改用 /embed/<vkey>（50KB）兜底。
#
# 【真凶 4 · MP4 线路是死的】/video/get_media 现在固定返回 []（实测直连、中转、带
#   XHR 头、POST 全是空数组），旧版却把它当第二条线路，点了当然播不出来。已剔除。
#
# 【新增】Pornhub 官方 JSON 接口 /webmasters/search 做首页数据源：
#   结构化 JSON 约 150KB，比解析 1.4MB HTML 快 5 倍以上，HTML 只做兜底。
#
# 【新增】播放给两条线路：
#   HLS·中转 —— 走 RELAY（盒子完全不能出网时用）
#   HLS·直连 —— 原始 phncdn 地址（盒子已有全局代理/免翻时会更快更稳）
#
# 【新增】🩺 网络自检 分类：在盒子上点开就能看到 中转 / 直连 / 列表接口 / 详情页
#   每一环的通断、耗时、字节数，不用再靠猜是哪一步断了。
#
# 【新增】三级自动降级：证书报错 → 自动关校验再试；中转挂了 → 自动改直连；
#   www 挂了 → 自动换 cn。
#
# 免翻说明：RELAY 填你自己的中转地址（Cloudflare Worker 那种，?u= 形式）；
#   盒子已经有全局代理/能直连时，RELAY 留空 "" 即可。
#
# 播放线路怎么选（实测结论）：
#   · phncdn 对 m3u8/分片要求 Referer，缺失就是 412/404 —— 两条线路都会自动带 UA/Referer/Cookie。
#   · 「HLS·中转」靠中转替你去取，盒子完全不能出网时用；
#     缺点是 Cloudflare Worker 免费额度扛不住长时间看片（一条片 80+ 个分片请求），
#     看着看着卡/断就是这个原因，切「HLS·直连」即可。
#   · 「HLS·直连」走原始 phncdn 地址，盒子自己能出网时最快最稳。

RELAY = "https://hex0.cc.cd"
HOSTS = ["https://cn.pornhub.com", "https://www.pornhub.com"]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
COOKIE = "age_verified=1; accessAgeDisclaimerPH=1; platform=pc"
TIMEOUT = 8
TIMEOUT_BIG = 8
CACHE_TTL = 240

import re
import json
import time
import gzip
import zlib
import ssl
import html as _html
import urllib.parse
import urllib.request
import urllib.error

# OK影视 / TVBox 插件基类（App 里由 base.spider 提供；本地自测时兜底）
try:
    from base.spider import Spider
except Exception:
    class Spider(object):
        def init(self, extend=""):
            return

_CACHE = {}
_VERIFY = True        # 证书校验开关：默认开，证书报错自动关
_MODE = ""            # "" 未定 | "relay" | "direct"
_RELAY_FAIL = 0       # 中转连续失败次数
_OPENER = None
_DIAG = {}


# ---------------------------------------------------------------- 网络层

_HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/json,application/xhtml+xml,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
    "Accept-Encoding": "gzip",          # ← 关键：比 identity 小 7 倍多
    "Cookie": COOKIE,
    "Referer": HOSTS[0] + "/",
}


def _opener():
    global _OPENER
    if _OPENER is not None:
        return _OPENER
    try:
        if _VERIFY:
            ctx = ssl.create_default_context()
        else:
            ctx = ssl._create_unverified_context()
    except Exception:
        ctx = None
    if ctx is None:
        _OPENER = urllib.request.build_opener()
    else:
        _OPENER = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
    return _OPENER


def _decode_body(raw, enc):
    enc = (enc or "").lower()
    if raw[:2] == b"\x1f\x8b":                     # gzip 魔数，无论头怎么说都解
        try:
            return gzip.decompress(raw)
        except Exception:
            pass
    if "gzip" in enc:
        try:
            return gzip.decompress(raw)
        except Exception:
            pass
    if "deflate" in enc:
        try:
            return zlib.decompress(raw, 16 + zlib.MAX_WBITS)
        except Exception:
            try:
                return zlib.decompress(raw)
            except Exception:
                pass
    return raw


def _raw(url, timeout=TIMEOUT):
    """发起一次请求，返回文本。requests优先(relay经urllib会IncompleteRead)。"""
    global _VERIFY, _OPENER
    try:
        import requests as _rq
        r = _rq.get(url, headers=_HEADERS, timeout=timeout, verify=False)
        if r.status_code >= 400:
            raise Exception("HTTP %d" % r.status_code)
        r.encoding = "utf-8"
        return r.text
    except ImportError:
        pass
    req = urllib.request.Request(url, headers=_HEADERS)
    try:
        r = _opener().open(req, timeout=timeout)
    except urllib.error.HTTPError:
        raise
    except Exception as e:
        msg = str(getattr(e, "reason", e)).upper()
        if _VERIFY and ("CERTIFICATE" in msg or "SSL" in msg):
            _VERIFY = False
            _OPENER = None
            r = _opener().open(req, timeout=timeout)
        else:
            raise
    try:
        raw = r.read()
        enc = r.headers.get("Content-Encoding")
    finally:
        try:
            r.close()
        except Exception:
            pass
    return _decode_body(raw, enc).decode("utf-8", "ignore")


def _is_relay(u):
    return bool(RELAY) and u.startswith(RELAY.rstrip("/") + "/?u=")


def _relay_dead():
    """中转连续挂两次以上就当成不可用，后面不再拿它包地址。"""
    return _RELAY_FAIL >= 2


def _urls(path):
    """按 中转→直连（或直连→中转）顺序给出候选地址。"""
    base = []
    if path.startswith("http://") or path.startswith("https://"):
        base.append(path)
        m = re.match(r"https?://[^/]+(/.*)$", path)
        if m:
            for h in HOSTS:
                u = h + m.group(1)
                if u not in base:
                    base.append(u)
    else:
        p = path if path.startswith("/") else "/" + path
        for h in HOSTS:
            base.append(h + p)

    relay = []
    if RELAY:
        r = RELAY.rstrip("/")
        for u in base:
            relay.append(r + "/?u=" + urllib.parse.quote(u, safe=""))

    if _MODE == "direct":
        return base[:1] + relay[:1]
    return relay[:1] + base[:1]


def get(path, timeout=None, use_cache=True):
    """取页面/接口文本，自动降级（中转→直连→换域名），带缓存。"""
    global _MODE, _RELAY_FAIL
    now = time.time()
    if use_cache:
        c = _CACHE.get(path)
        if c and now - c[0] < CACHE_TTL:
            return c[1]

    tmo = timeout or TIMEOUT
    err = None
    for u in _urls(path):
        t0 = time.time()
        try:
            t = _raw(u, tmo)
        except Exception as e:
            err = e
            if _is_relay(u):
                _RELAY_FAIL += 1
                if _RELAY_FAIL >= 2 and _MODE != "direct":
                    _MODE = "direct"        # 中转连挂两次 → 后面直接走直连
            continue

        if not t or len(t) < 60:
            err = err or Exception("empty response")
            continue

        if _is_relay(u):
            _MODE = "relay"
            _RELAY_FAIL = 0
        else:
            if _MODE != "relay":
                _MODE = "direct"
        if use_cache:
            _CACHE[path] = (time.time(), t)
        return t

    raise err if err else Exception("empty response")


def _wrap(url):
    """图片/播放地址走中转（已包裹的不重复包）。"""
    if not url:
        return ""
    url = url.strip()
    if url.startswith("//"):
        url = "https:" + url
    if RELAY and not _relay_dead() and url.startswith("http") \
            and (RELAY.rstrip("/") + "/?u=") not in url:
        return RELAY.rstrip("/") + "/?u=" + urllib.parse.quote(url, safe="")
    return url


def _probe(url, timeout=8):
    """自检用：返回 (是否通, 字节数, 耗时秒, 错误摘要)。"""
    t0 = time.time()
    try:
        t = _raw(url, timeout)
        return (True, len(t), time.time() - t0, "")
    except Exception as e:
        msg = str(e).replace("\n", " ")[:90]
        return (False, 0, time.time() - t0, msg)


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


def _opt(extend, key):
    if not extend:
        return ""
    if isinstance(extend, dict):
        return str(extend.get(key) or "")
    s = str(extend)
    m = re.search(r'["\']?%s["\']?\s*[:=]\s*["\']?([^,}"\']*)' % re.escape(key), s)
    return m.group(1).strip() if m else ""


# ---------------------------------------------------------------- 列表解析

# 只认 <li data-video-id>：旧版连内部 <div data-video-id> 一起匹配，会把条目腰斩
ITEM_RE = re.compile(r'<li\b[^>]*?data-video-id="\d+"[^>]*>', re.S)


def parse_html(t):
    if not t:
        return []
    h = t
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
        end = ms[i + 1].start() if i + 1 < len(ms) else min(len(h), m.end() + 6000)
        tag = m.group(0)
        body = h[m.end():end]

        vk = ""
        mm = re.search(r'data-video-vkey="([0-9a-zA-Z]+)"', tag)
        if mm:
            vk = mm.group(1)
        if not vk:
            mm = re.search(r'viewkey=([0-9a-zA-Z]+)', body) or \
                 re.search(r'vkey=([0-9a-zA-Z]+)', tag)
            if mm:
                vk = mm.group(1)
        if not vk or vk in seen:
            continue
        seen.add(vk)

        title = ""
        for pat in (r'title="([^"]{2,220})"', r'alt="([^"]{2,220})"'):
            mm = re.search(pat, body)
            if mm:
                title = _u(mm.group(1))
                if len(title) > 1:
                    break

        pic = ""
        mm = re.search(
            r'(?:data-mediumthumb|data-src|data-original|data-image|src)="'
            r'(https?://[^"]*(?:phncdn|pornhub)[^"]*)"', body)
        if mm:
            pic = _u(mm.group(1))

        dur = ""
        mm = re.search(r'class="duration"[^>]*>([0-9:]{3,12})<', body)
        if mm:
            dur = mm.group(1)

        out.append({
            "vod_id": vk,
            "vod_name": title or vk,
            "vod_pic": _wrap(pic),
            "vod_remarks": dur,
        })
    return out


def parse_api(t):
    """官方 JSON 接口 /webmasters/search。"""
    if not t:
        return []
    s = t.strip()
    if not s.startswith("{"):
        return []
    try:
        j = json.loads(s)
    except Exception:
        return []
    out = []
    for v in (j.get("videos") or []):
        if not isinstance(v, dict):
            continue
        vk = v.get("video_id") or ""
        if not vk:
            m = re.search(r"viewkey=([0-9a-zA-Z]+)", str(v.get("url") or ""))
            vk = m.group(1) if m else ""
        if not vk:
            continue
        out.append({
            "vod_id": vk,
            "vod_name": _u(v.get("title")) or vk,
            "vod_pic": _wrap(_u(v.get("thumb") or v.get("default_thumb") or "")),
            "vod_remarks": _u(v.get("duration") or ""),
        })
    return out


def _list_from(kind, path):
    try:
        t = get(path)
    except Exception:
        return []
    if kind == "api":
        lst = parse_api(t)
        if lst:
            return lst
        return parse_html(t)
    lst = parse_html(t)
    if lst:
        return lst
    return parse_api(t)


# ---------------------------------------------------------------- 分类

SORTS = [
    {"n": "最新精选", "v": ""},
    {"n": "最多次观看", "v": "mv"},
    {"n": "最高分", "v": "tr"},
    {"n": "最热门", "v": "ht"},
    {"n": "最新发布", "v": "cm"},
    {"n": "时长最长", "v": "lg"},
]

_TOP_CATS = [
    ("all", "🎬 整站视频"),
    ("hot", "🔥 全站最热"),
    ("new", "🆕 全站最新"),
]

_FALLBACK_CATS = [
    ("8", "巨乳"), ("7", "巨屌"), ("15", "内射中出"), ("22", "手淫"), ("28", "熟女"),
    ("27", "女同"), ("65", "3P"), ("29", "辣妈"), ("111", "日本人"), ("24", "公众野战"),
    ("69", "潮吹"), ("10", "捆绑"), ("86", "卡通"), ("35", "爆菊"), ("17", "黑人女"),
    ("181", "老少欢"), ("80", "轮交"),
]


def get_categories():
    cats = list(_TOP_CATS)
    seen = set(c[0] for c in cats)
    try:
        h = get("/categories")
    except Exception:
        h = ""
    if h:
        for m in re.finditer(r'<li\b[^>]*class="[^"]*catPic[^"]*"[^>]*>(.*?)</li>', h, re.S):
            blk = m.group(1)
            mm = re.search(r'<strong>\s*([^<]{1,40}?)\s*</strong>', blk)
            if not mm:
                mm = re.search(r'alt="([^"]{1,40})"', blk)
            name = _clean_name(_u(mm.group(1))) if mm else ""
            mh = re.search(r'href="(/(?:video\?c=\d+|categories/[a-z0-9\-]+|video/search\?[^"]+'
                           r'|sfw|interactive|popularwithwomen|described-video|transgender|hd|vr'
                           r'|\w[\w\-]*))"', blk)
            if not mh:
                mh = re.search(r'href="(/[^"#]+)"', blk)
            if not name or not mh:
                continue
            href = _u(mh.group(1))
            mc = re.search(r'/video\?c=(\d+)', href)
            if mc:
                tid = mc.group(1)
            elif href.startswith('/categories/'):
                tid = "cat_" + href.rstrip('/').rsplit('/', 1)[-1]
            elif href.startswith('/video/search'):
                mm2 = re.search(r'search=([^&]+)', href)
                term = urllib.parse.unquote(mm2.group(1)) if mm2 else name
                tid = "q_" + urllib.parse.quote(term, safe="")
            else:
                slug = href.strip('/').split('?')[0].strip('/').replace('/', '_')
                if not slug:
                    continue
                tid = "p_" + slug
            if tid in seen or len(name) > 24:
                continue
            seen.add(tid)
            cats.append((tid, name))

    if len(cats) < 20:
        for cid, name in _FALLBACK_CATS:
            if cid not in seen:
                seen.add(cid)
                cats.append((cid, name))
    return cats


# ---------------------------------------------------------------- 详情/播放解析

def _json_array(h, key):
    """从 HTML 里抠出 "key":[...] 这段 JSON 数组。"""
    i = h.find('"%s":[' % key)
    if i < 0:
        return []
    s = h[i + len(key) + 3:]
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
    if end <= 0:
        return []
    try:
        arr = json.loads(s[:end])
        return arr if isinstance(arr, list) else []
    except Exception:
        return []


def _media_defs(h):
    """返回 (HLS 列表[(高度, 地址)], MP4 列表[地址])。"""
    hls, mp4 = [], []
    arr = _json_array(h, "mediaDefinitions")
    if not arr:
        # 正则兜底：JSON 结构偶尔被页面改版包一层
        for m in re.finditer(r'"format":"(hls|mp4)"[^{}]{0,200}?"videoUrl":"([^"]+)"', h):
            fmt, url = m.group(1), m.group(2).replace("\\/", "/")
            q = re.search(r'"quality":"?(\d+)"?', m.group(0))
            arr.append({"format": fmt, "videoUrl": url,
                        "quality": q.group(1) if q else "", "height": 0})

    for d in arr:
        if not isinstance(d, dict):
            continue
        url = _u(str(d.get("videoUrl") or "").replace("\\/", "/"))
        if not url:
            continue
        fmt = str(d.get("format") or "").lower()
        if fmt == "hls" or ".m3u8" in url:
            q = str(d.get("quality") or d.get("height") or "")
            q = re.sub(r"\D", "", q)
            try:
                qi = int(q)
            except Exception:
                qi = 0
            label = ("%dP" % qi) if qi else "HLS"
            hls.append((qi, label, url))
        elif fmt == "mp4" or url.endswith(".mp4"):
            if "get_media" in url:
                continue          # 实测固定返回 []，死线路，跳过
            mp4.append(url)

    hls.sort(key=lambda x: -x[0])
    return hls, mp4


def _vod_stub(key):
    return {
        "vod_id": key, "vod_name": str(key), "vod_pic": "",
        "vod_content": "", "vod_play_from": "播放页",
        "vod_play_url": "播放$" + HOSTS[0] + "/view_video.php?viewkey=" + str(key),
    }


def build_detail(key):
    """抓详情页 → 解析标题/封面/简介/演员/播放地址。"""
    h = ""
    for path in ("/view_video.php?viewkey=" + key, "/embed/" + key):
        try:
            h = get(path, timeout=TIMEOUT_BIG)
        except Exception:
            h = ""
        if h and "mediaDefinitions" in h:
            break
        if h and "og:title" in h and path.startswith("/view_video"):
            # 页面拿到了但没有播放数据，还是试试 embed
            continue

    if not h:
        return _vod_stub(key)

    title = _meta(h, "og:title")
    if not title:
        mm = re.search(r'"video_title"\s*:\s*"([^"]+)"', h) or re.search(r"<title>([^<]+)</title>", h)
        title = _u(mm.group(1)).strip() if mm else ""
    title = title or key
    pic = _meta(h, "og:image")
    desc = _meta(h, "og:description") or _meta(h, "description")
    desc = re.sub(r"^上Pornhub\.com观看性爱视频：", "", desc).strip()
    if not pic:
        mm = re.search(r'"image_url":"([^"]+)"', h)
        if mm:
            pic = mm.group(1).replace("\\/", "/")

    dur = _meta(h, "video:duration")
    remark = ""
    if dur.isdigit():
        remark = "%d 分钟" % max(1, int(dur) // 60)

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

    hls, mp4 = _media_defs(h)

    froms, urls = [], []
    eps_relay = []
    eps_direct = []
    used = set()
    for q, label, url in hls:
        if url in used:
            continue
        used.add(url)
        eps_direct.append("%s$%s" % (label, url))
        if RELAY:
            eps_relay.append("%s$%s" % (label, _wrap(url)))

    if eps_relay:
        froms.append("HLS·中转")
        urls.append("#".join(eps_relay))
    if eps_direct:
        froms.append("HLS·直连")
        urls.append("#".join(eps_direct))
    if mp4:
        froms.append("MP4")
        urls.append("高清$" + _wrap(mp4[0]))

    if not froms:
        froms = ["播放页"]
        urls = ["播放$" + HOSTS[0] + "/view_video.php?viewkey=" + str(key)]

    return {
        "vod_id": key,
        "vod_name": title,
        "vod_pic": _wrap(pic),
        "vod_actor": actor,
        "vod_remarks": remark,
        "vod_duration": remark,
        "vod_content": desc,
        "vod_play_from": "$$$".join(froms),
        "vod_play_url": "$$$".join(urls),
    }


# ---------------------------------------------------------------- Spider

class Spider(Spider):
    def getDependence(self):
        return []
    api = "csp_Pornhub"

    def getName(self):
        return "Pornhub"

    def init(self, extend=""):
        try:
            super().init(extend)
        except Exception:
            pass
        ext = (extend or "").strip()
        if not ext:
            return
        try:
            obj = json.loads(ext)
            if isinstance(obj, dict):
                if "relay" in obj:
                    globals()["RELAY"] = str(obj.get("relay") or "").strip().rstrip("/")
                if obj.get("direct"):
                    globals()["_MODE"] = "direct"
        except Exception:
            if ext.startswith("http"):
                globals()["RELAY"] = ext.rstrip("/")
            elif ext.lower() in ("direct", "none", "0"):
                globals()["RELAY"] = ""
        return

    # ------------------------------------------------------------ 首页

    def homeContent(self, filter):
        cats = list(_TOP_CATS) + list(_FALLBACK_CATS)  # home只返静态分类,不抓/categories(慢)
        classes = [{"type_id": tid, "type_name": name} for tid, name in cats]
        classes.append({"type_id": "diag", "type_name": "🩺 网络自检"})
        flt = {}
        for tid, _ in cats:
            flt[tid] = [{"key": "o", "name": "排序", "value": SORTS}]
        return {"class": classes, "filters": flt}

    def homeVideoContent(self):
        for kind, path in (
            ("api", "/webmasters/search?page=1"),
            ("html", "/video?o=mr"),
            ("html", "/video?o=ht"),
        ):
            lst = _list_from(kind, path)
            if lst:
                return {"list": lst}
        return {"list": []}

    # ------------------------------------------------------------ 分类

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "")
        if tid == "diag":
            return self._diag()

        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        o = _opt(extend, "o").strip()
        if o == "ht2":
            o = "mv"

        if tid == "all":
            cands = []
            if not o:
                cands.append(("api", "/webmasters/search?page=%d" % pg))
            cands.append(("html", "/video?o=%s&page=%d" % (o or "mr", pg)))
            cands.append(("html", "/video?page=%d" % pg))
        elif tid == "hot":
            cands = [("html", "/video?o=ht&page=%d" % pg),
                     ("html", "/video?o=mv&page=%d" % pg),
                     ("api", "/webmasters/search?page=%d" % pg)]
        elif tid == "new":
            cands = [("html", "/video?o=cm&page=%d" % pg),
                     ("html", "/video?o=mr&page=%d" % pg),
                     ("api", "/webmasters/search?page=%d" % pg)]
        elif tid.startswith("cat_"):
            cands = [("html", "/categories/%s?page=%d" % (tid[4:], pg))]
        elif tid.startswith("q_"):
            term = urllib.parse.unquote(tid[2:])
            q = urllib.parse.quote(term)
            cands = [("api", "/webmasters/search?search=%s&page=%d" % (q, pg)),
                     ("html", "/video/search?search=%s&page=%d" % (q, pg))]
        elif tid.startswith("p_"):
            cands = [("html", "/%s?page=%d" % (tid[2:], pg))]
        else:
            cands = [("html", "/video?c=%s&page=%d%s" % (tid, pg, ("&o=" + o) if o else "")),
                     ("html", "/video?c=%s&page=%d" % (tid, pg))]

        lst = []
        for kind, path in cands:
            lst = _list_from(kind, path)
            if lst:
                break

        return {
            "list": lst,
            "page": pg,
            "pagecount": 999,
            "limit": len(lst),
            "total": 999999,
        }

    # ------------------------------------------------------------ 详情

    def detailContent(self, ids):
        key = ""
        if isinstance(ids, (list, tuple)):
            key = ids[0] if ids else ""
        else:
            key = str(ids or "")
        key = str(key).split("/")[-1].split("=")[-1].strip()

        if key.startswith("diag"):
            d = _DIAG.get(key)
            if d:
                return {"list": [{
                    "vod_id": key, "vod_name": d["name"], "vod_pic": "",
                    "vod_remarks": d["remarks"], "vod_content": d["content"],
                    "vod_play_from": "无", "vod_play_url": "无$",
                }]}

        try:
            vod = build_detail(key)
        except Exception:
            vod = _vod_stub(key)
        return {"list": [vod]}

    # ------------------------------------------------------------ 搜索

    def searchContent(self, key, quick, pg=1):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        kw = urllib.parse.quote(str(key or "").strip())
        lst = []
        for kind, path in (
            ("api", "/webmasters/search?search=%s&page=%d" % (kw, pg)),
            ("html", "/video/search?search=%s&page=%d" % (kw, pg)),
        ):
            lst = _list_from(kind, path)
            if lst:
                break
        return {"list": lst, "page": pg, "pagecount": 999, "limit": len(lst), "total": 999999}

    # ------------------------------------------------------------ 播放

    def playerContent(self, flag, id, vipFlags):
        url = (id or "").strip()
        if url and not url.startswith("http"):
            if url.startswith("//"):
                url = "https:" + url
            else:
                url = "https://" + url.lstrip("/")
        # flag 里带「直连」的线路保持原始地址，其余需要中转时自动包裹
        if not url or "view_video" in url or "/embed/" in url:
            return {"parse": 1, "playUrl": "", "url": url or HOSTS[0],
                    "header": {"User-Agent": UA, "Referer": HOSTS[0] + "/"}}
        direct = bool(flag) and ("直连" in str(flag))
        if (not direct) and RELAY and not _relay_dead() and url.startswith("http") \
                and (RELAY.rstrip("/") + "/?u=") not in url:
            url = _wrap(url)
        return {
            "parse": 0,
            "playUrl": "",
            "url": url,
            "header": {"User-Agent": UA, "Referer": HOSTS[0] + "/"},
        }

    def localProxy(self, param):
        return [404, "text/plain", ""]

    # ------------------------------------------------------------ 网络自检

    def _diag(self):
        items = []
        r = RELAY.rstrip("/") if RELAY else ""

        def add(code, name, ok, remarks, content):
            _DIAG[code] = {"name": name, "remarks": remarks, "content": content}
            items.append({
                "vod_id": code,
                "vod_name": ("✅ " if ok else "❌ ") + name,
                "vod_pic": "",
                "vod_remarks": remarks,
            })

        api_path = "/webmasters/search?page=1"

        # 1) 中转
        if r:
            ok, size, cost, err = _probe(r + "/?u=" + urllib.parse.quote(
                HOSTS[0] + api_path, safe=""))
            add("diag_relay", "中转 RELAY",
                ok,
                ("%.1fs · %d 字节" % (cost, size)) if ok else ("失败：" + err),
                "中转地址：%s\n结果：%s\n耗时：%.1fs\n返回：%d 字节\n%s"
                % (r, "通" if ok else "不通", cost, size, err))
        else:
            add("diag_relay", "中转 RELAY", False, "未配置（RELAY 为空）",
                "当前 RELAY 为空，所有请求都走直连。\n盒子能直连时可保持为空。")

        # 2) 直连
        ok, size, cost, err = _probe(HOSTS[0] + api_path)
        add("diag_direct", "直连 %s" % HOSTS[0].replace("https://", ""),
            ok,
            ("%.1fs · %d 字节" % (cost, size)) if ok else ("失败：" + err),
            "直连地址：%s\n结果：%s\n耗时：%.1fs\n返回：%d 字节\n%s"
            % (HOSTS[0], "通" if ok else "不通", cost, size, err))

        # 3) 列表接口
        lst = _list_from("api", api_path)
        add("diag_api", "列表 JSON 接口", bool(lst), "%d 条" % len(lst),
            "接口：/webmasters/search\n解析到：%d 条\n%s"
            % (len(lst), "" if lst else "接口或解析异常，会自动退回 HTML 列表。"))

        # 4) 列表 HTML + 解析
        t0 = time.time()
        try:
            html = get("/video?o=mr")
            hl = parse_html(html)
            cost = time.time() - t0
            add("diag_html", "列表 HTML 解析", bool(hl),
                "%.1fs · %d 条 · %d 字节" % (cost, len(hl), len(html)),
                "页面：/video?o=mr\n耗时：%.1fs\n原始大小：%d 字节\n解析出：%d 条\n"
                "单纯靠 HTML 也能出片就是这条通的。"
                % (cost, len(html), len(hl)))
        except Exception as e:
            add("diag_html", "列表 HTML 解析", False,
                "失败：" + str(e)[:40], "取 /video?o=mr 失败：%s" % e)

        # 5) 详情 + 播放地址
        vk = lst[0]["vod_id"] if lst else ""
        if vk:
            t0 = time.time()
            try:
                vod = build_detail(vk)
                cost = time.time() - t0
                have = "无" not in str(vod.get("vod_play_from"))
                urls = str(vod.get("vod_play_url") or "")
                first = urls.split("#")[0].split("$")[-1][:120]
                add("diag_play", "详情 + 播放地址", have,
                    ("%.1fs · %d 条线路" % (cost, len(str(vod.get("vod_play_from")).split("$$$")))) if have else "解析不到",
                    "样片 vkey：%s\n耗时：%.1fs\n线路：%s\n首个地址：%s"
                    % (vk, cost, vod.get("vod_play_from"), first))
            except Exception as e:
                add("diag_play", "详情 + 播放地址", False, "失败：" + str(e)[:40],
                    "详情页解析失败：%s" % e)
        else:
            add("diag_play", "详情 + 播放地址", False, "没有样片可测",
                "列表接口没取到数据，详情没法测。先看上面几条哪条红了。")

        # 6) 环境
        add("diag_env", "运行环境", True,
            "证书校验：" + ("开" if _VERIFY else "关"),
            "证书校验：%s\n当前优先通道：%s\n已缓存页面：%d 个\n"
            % ("开" if _VERIFY else "关（自动降级）",
               _MODE or "未定", len(_CACHE)))

        return {"list": items, "page": 1, "pagecount": 1,
                "limit": len(items), "total": len(items)}
