# -*- coding: utf-8 -*-
"""
鲍鱼影视 - FongMi TV type=3 Python 源
聚合：TEENXY + XVideos + XNXX + Porntrex + Pornhub

严格遵循官方接口：
- 继承 base.spider.Spider，类名 Spider
- 仅用 self.net（禁止 requests / httpx / urllib）
- 同步 def，Result 字段与手册一致
"""
from base.spider import Spider as BaseSpider
import re
from urllib.parse import quote, urljoin
from html import unescape


class Spider(BaseSpider):
    HOST = "https://teenxy.com"
    # 拦截含未成年人暗示关键词的标题（站点侧也可能误标）
    BLOCK = (
        "teen", "schoolgirl", "school girl", "college girl",
        "18 year", "18-year", "young girl", "little girl",
        "underage", "lolita", "preteen",
    )

    def init(self, extend=""):
        self.ua = (
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
            "Mobile/15E148 Safari/604.1"
        )
        self.hdr = {
            "User-Agent": self.ua,
            "Referer": self.HOST + "/",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }

    # ------------------------------------------------------------------ #
    # 工具
    # ------------------------------------------------------------------ #
    def _get(self, url, referer=None):
        h = dict(self.hdr)
        if referer:
            h["Referer"] = referer
        try:
            r = self.net.get(url, headers=h)
            return getattr(r, "text", "") or ""
        except Exception:
            return ""

    def _clean(self, s):
        return unescape(re.sub(r"<[^>]+>", "", s or "")).strip()

    def _blocked(self, title):
        t = (title or "").lower()
        return any(w in t for w in self.BLOCK)

    def _pic(self, raw, host=""):
        if not raw:
            return ""
        raw = raw.strip()
        # TEENXY 站内简写 /12000/12302/1 → CDN 封面
        m = re.match(r"^/(\d+)/(\d+)/1$", raw)
        if m:
            return "https://icdn04.teenxy.com/%s/%s/preview_360p.mp4.jpg" % (
                m.group(1), m.group(2)
            )
        if raw.startswith("//"):
            return "https:" + raw
        if raw.startswith("/"):
            return (host or self.HOST) + raw
        return raw

    # ------------------------------------------------------------------ #
    # home
    # ------------------------------------------------------------------ #
    def homeContent(self, filter):
        cats = [
            ("xv|chinese influencer", "中国网红"),
            ("xv|tanhua chinese", "探花"),
            ("xv|chinese camgirl", "糖心Vlog"),
            ("xv|chinese model", "天美"),
            ("xv|chinese model pink", "蜜桃"),
            ("xv|chinese", "91制片厂"),
            ("teenxy|search/Nikia", "TEENXY·Nikia"),
            ("teenxy|asian-porn", "TEENXY·亚洲"),
            ("teenxy|russian-porno", "TEENXY·俄罗斯"),
            ("teenxy|couple", "TEENXY·双人"),
            ("teenxy|lesbians", "TEENXY·女同"),
            ("teenxy|beautiful", "TEENXY"),
            ("teenxy|search/blonde%20beautiful", "TEENXY·金发美女"),
            ("teenxy|search/brunette%20beautiful", "TEENXY·黑发美女"),
            ("teenxy|search/WOWGIRLS", "TEENXY·WOWGIRLS"),
            ("teenxy|search/MetArt", "TEENXY·MetArt"),
            ("teenxy|search/SexArt", "TEENXY·SexArt"),
            ("teenxy|search/Hegre", "TEENXY·Hegre"),
            ("teenxy|search/Femjoy", "TEENXY·Femjoy"),
            ("teenxy|search/Playboy", "TEENXY·Playboy"),
            ("teenxy|search/Vixen", "TEENXY·Vixen"),
            ("teenxy|search/X-Art", "TEENXY·X-Art"),
            ("teenxy|search/Joymii", "TEENXY·Joymii"),
            ("teenxy|search/Brazzers", "TEENXY·Brazzers"),
            ("teenxy|search/Tushy", "TEENXY·Tushy"),
            ("teenxy|search/Blacked", "TEENXY·Blacked"),
            ("teenxy|search/masturbation", "TEENXY·自慰"),
            ("xv|mpl studios", "XVideos·MPL"),
            ("xv|pink pussy hd", "XVideos"),
            ("xv|korean", "XVideos·韩国"),
            ("xv|japanese", "XVideos·日本"),
            ("xv|chinese", "XVideos·中国"),
            ("xv|thai", "XVideos·泰国"),
            ("xv|home", "XVideos·最新"),
            ("xv|russian", "XVideos·俄罗斯"),
            ("xv|asian model", "XVideos·亚洲"),
            ("xv|onlyfans model", "XVideos·OnlyFans"),
            ("xv|european model", "XVideos·欧美"),
            ("xv|lesbian two girls", "XVideos·女女"),
            ("xv|shemale", "XVideos·人妖"),
            ("xv|masturbation", "XVideos·自慰"),
            ("xv|brazzers european", "Brazzers欧美"),
            ("xv|vixen european", "Vixen欧美"),
            ("xnxx|home", "XNXX·热门"),
            ("xnxx|asian", "XNXX·亚洲"),
            ("porntrex|latest-updates", "Porntrex·最新"),
            ("porntrex|categories/asian", "Porntrex·亚洲"),
            ("porntrex|search/Nikia", "Porntrex·Nikia"),
            ("ph|mv", "Pornhub·热门"),
            ("ph|asian", "Pornhub·亚洲"),
        ]
        return {
            "class": [{"type_id": t, "type_name": n} for t, n in cats],
        }

    def homeVideoContent(self):
        html = self._get(self.HOST + "/search/Nikia/")
        return {"list": self._parse_teenxy(html)}

    # ------------------------------------------------------------------ #
    # category
    # ------------------------------------------------------------------ #
    def categoryContent(self, tid, pg, filter, extend):
        tid = tid or "teenxy|search/Nikia"
        try:
            page = max(1, int(pg or 1))
        except Exception:
            page = 1
        site, _, path = tid.partition("|")
        path = (path or "").strip("/")
        vids = []
        pagecount = 999

        try:
            if site == "xv":
                if path == "home":
                    url = (
                        "https://www.xvideos.com/"
                        if page <= 1
                        else "https://www.xvideos.com/new/%d" % (page - 1)
                    )
                else:
                    url = "https://www.xvideos.com/?k=%s&p=%d" % (
                        quote(path), page - 1
                    )
                vids = self._parse_xv(
                    self._get(url, "https://www.xvideos.com/"),
                    "https://www.xvideos.com",
                    "XVideos",
                )
            elif site == "xnxx":
                if path == "home":
                    url = (
                        "https://www.xnxx.com/best"
                        if page <= 1
                        else "https://www.xnxx.com/search/asian/%d" % (page - 1)
                    )
                else:
                    url = "https://www.xnxx.com/search/%s/%d" % (
                        quote(path), page - 1
                    )
                vids = self._parse_xv(
                    self._get(url, "https://www.xnxx.com/"),
                    "https://www.xnxx.com",
                    "XNXX",
                )
            elif site == "porntrex":
                base = "https://www.porntrex.com/" + path + "/"
                url = base if page <= 1 else base + "%d/" % page
                vids = self._parse_porntrex(
                    self._get(url, "https://www.porntrex.com/")
                )
            elif site == "ph":
                if path == "asian":
                    url = "https://www.pornhub.com/video?c=1&page=%d" % page
                else:
                    url = "https://www.pornhub.com/video?o=mv&page=%d" % page
                vids = self._parse_ph(
                    self._get(url, "https://www.pornhub.com/")
                )
            else:
                # teenxy
                path = path or "search/Nikia"
                url = (
                    "%s/%s/" % (self.HOST, path)
                    if page <= 1
                    else "%s/%s/%d/" % (self.HOST, path, page)
                )
                vids = self._parse_teenxy(self._get(url))
                for v in vids:
                    rm = v.get("vod_remarks") or ""
                    v["vod_remarks"] = ("TEENXY " + rm).strip()
        except Exception:
            vids = []

        # 去重
        seen, uniq = set(), []
        for v in vids:
            vid = v.get("vod_id")
            if vid and vid not in seen:
                seen.add(vid)
                uniq.append(v)

        return {
            "list": uniq,
            "page": page,
            "pagecount": pagecount if uniq else 1,
            "limit": 60,
            "total": 999999 if uniq else 0,
        }

    # ------------------------------------------------------------------ #
    # search（顺序请求五站，不用线程池）
    # ------------------------------------------------------------------ #
    def searchContent(self, key, quick, pg="1"):
        key = (key or "").strip()
        if not key:
            return {"list": [], "page": 1, "pagecount": 1, "limit": 60, "total": 0}

        parts = []
        # TEENXY
        t = self._parse_teenxy(
            self._get("%s/search/%s/" % (self.HOST, quote(key)))
        )
        for v in t:
            rm = v.get("vod_remarks") or ""
            v["vod_remarks"] = ("TEENXY " + rm).strip()
        parts.append(t)
        # XVideos
        parts.append(
            self._parse_xv(
                self._get(
                    "https://www.xvideos.com/?k=%s" % quote(key),
                    "https://www.xvideos.com/",
                ),
                "https://www.xvideos.com",
                "XVideos",
            )
        )
        # XNXX
        parts.append(
            self._parse_xv(
                self._get(
                    "https://www.xnxx.com/search/%s" % quote(key),
                    "https://www.xnxx.com/",
                ),
                "https://www.xnxx.com",
                "XNXX",
            )
        )
        # Porntrex
        parts.append(
            self._parse_porntrex(
                self._get(
                    "https://www.porntrex.com/search/%s/" % quote(key),
                    "https://www.porntrex.com/",
                )
            )
        )
        # Pornhub
        parts.append(
            self._parse_ph(
                self._get(
                    "https://www.pornhub.com/video/search?search=%s" % quote(key),
                    "https://www.pornhub.com/",
                )
            )
        )

        seen, vids = set(), []
        for part in parts:
            for v in part:
                vid = v.get("vod_id")
                if vid and vid not in seen:
                    seen.add(vid)
                    vids.append(v)
        return {
            "list": vids,
            "page": 1,
            "pagecount": 1,
            "limit": 200,
            "total": len(vids),
        }

    # ------------------------------------------------------------------ #
    # detail
    # ------------------------------------------------------------------ #
    def detailContent(self, ids):
        out = []
        for page in ids:
            page = page or self.HOST
            title = page.rstrip("/").split("/")[-1].replace("-", " ").strip() or "视频"
            html = self._get(page, page if page.startswith("http") else self.HOST + "/")
            m = re.search(r'property="og:title"\s+content="([^"]+)"', html or "")
            if m and not self._blocked(m.group(1)):
                title = self._clean(m.group(1))
            pic = ""
            pm = re.search(r'property="og:image"\s+content="([^"]+)"', html or "")
            if pm:
                pic = pm.group(1)

            # 单线路：播放值 = 页面 URL，player 再解析直链
            play_val = page
            out.append(
                {
                    "vod_id": page,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": "",
                    "vod_content": title,
                    "vod_play_from": "直链",
                    "vod_play_url": "播放$%s" % play_val,
                }
            )
        return {"list": out}

    # ------------------------------------------------------------------ #
    # player
    # ------------------------------------------------------------------ #
    def playerContent(self, flag, id, vipFlags):
        page = id or self.HOST
        headers = {
            "User-Agent": self.ua,
            "Referer": page if page.startswith("http") else self.HOST + "/",
            "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
        }

        url = ""
        try:
            if "xvideos.com" in page or "xnxx.com" in page:
                html = self._get(page, page).replace("\\/", "/")
                ms = re.findall(
                    r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', html
                )
                if ms:
                    url = ms[0]
            elif "pornhub.com" in page:
                html = self._get(page, page).replace("\\/", "/").replace("&amp;", "&")
                urls = sorted(
                    set(
                        re.findall(
                            r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', html
                        )
                    )
                )
                pick = [u for u in urls if "720P" in u] or urls[:1]
                if pick:
                    url = pick[0]
            elif "porntrex.com" in page:
                url = self._porntrex_direct(page)
            else:
                # TEENXY：优先 get_file → m3u8
                url = self._teenxy_m3u8(page)
                if not url:
                    url = self._scan_direct(page)
        except Exception:
            url = ""

        if url and url.startswith("http"):
            return {"parse": 0, "url": url, "header": headers}
        # 兜底：交给壳子嗅探
        return {"parse": 1, "url": page, "header": headers}

    def _teenxy_m3u8(self, page):
        html = self._get(page, page).replace("\\/", "/").replace("&amp;", "&")
        cands = [
            urljoin(self.HOST + "/", u)
            for u in re.findall(r'["\']([^"\']*get_file[^"\']*)["\']', html)
            if "preview" not in u.lower()
        ]
        if not cands:
            return ""
        # 用 net 跟一次跳转拿主列表
        try:
            r = self.net.get(
                cands[0],
                headers={
                    "User-Agent": self.ua,
                    "Referer": page,
                    "Accept": "*/*",
                },
            )
            text = getattr(r, "text", "") or ""
            final = getattr(r, "url", None) or cands[0]
            if "#EXTM3U" not in text:
                return ""
            # 已是媒体列表
            if "#EXTINF" in text:
                return final
            # master：取最后一档（通常最高）
            variants = [
                ln.strip()
                for ln in text.splitlines()
                if ln.strip() and not ln.startswith("#")
            ]
            if not variants:
                return final
            pick = variants[-1]
            for v in variants:
                if "1080" in v or "720" in v:
                    pick = v
                    break
            return urljoin(final, pick)
        except Exception:
            return ""

    def _scan_direct(self, page):
        html = self._get(page, page).replace("\\/", "/").replace("&amp;", "&")
        found = []
        for pat in (
            r'''(?:file|src|url|video_url|source)\s*[:=]\s*["']([^"']+\.(?:mp4|m3u8)[^"']*)["']''',
            r'''["'](https?://[^"']+\.(?:mp4|m3u8)[^"']*)["']''',
        ):
            for m in re.findall(pat, html, re.I):
                if (
                    m not in found
                    and "preview" not in m.lower()
                    and "trailer" not in m.lower()
                ):
                    found.append(m)
        if not found:
            return ""
        found.sort(key=lambda u: (0 if ".m3u8" in u.lower() else 1, -len(u)))
        return found[0]

    def _porntrex_direct(self, page):
        html = self._get(page, page).replace("\\/", "/")
        mp4 = [
            u
            for u in re.findall(
                r'https?://[^\s"\'<>]+\.mp4[^\s"\'<>]*', html
            )
            if "preview" not in u.lower() and "get_file" in u
        ]
        if not mp4:
            return ""
        for u in mp4:
            if "_720p" in u:
                return u
        return mp4[-1]

    # ------------------------------------------------------------------ #
    # 列表解析
    # ------------------------------------------------------------------ #
    def _parse_teenxy(self, page_html):
        items, seen = [], set()
        blocks = re.findall(
            r'<p class="item[^"]*">(.*?)</p>', page_html or "", re.S
        ) or [page_html or ""]
        for block in blocks:
            m = re.search(r'href="(/videos/\d+/[^"]+/)"', block)
            if not m or m.group(1) in seen:
                continue
            path = m.group(1)
            title_m = re.search(r'class="title">\s*(.*?)\s*</span>', block, re.S)
            alt_m = re.search(r'alt="([^"]+)"', block)
            title = self._clean(
                title_m.group(1)
                if title_m
                else (alt_m.group(1) if alt_m else "")
            )
            if not title:
                title = path.strip("/").split("/")[-1].replace("-", " ")
            if self._blocked(title):
                continue
            pic_m = re.search(r'data-src="([^"]+)"', block)
            pic = self._pic(pic_m.group(1) if pic_m else "")
            dur_m = re.search(r'class="duration">\s*([^<]+)</span>', block)
            seen.add(path)
            items.append(
                {
                    "vod_id": self.HOST + path,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": self._clean(dur_m.group(1)) if dur_m else "",
                }
            )
        return items

    def _parse_xv(self, page_html, host, site_name):
        items, seen = [], set()
        for block in (page_html or "").split("thumb-block")[1:]:
            m = re.search(r'href="(/video[.-][^"]+)"', block)
            if not m or m.group(1) in seen:
                continue
            path = m.group(1)
            title_m = re.search(
                r'class="title">\s*<a[^>]*title="([^"]+)"', block, re.S
            )
            if not title_m:
                title_m = re.search(r'title="([^"]+)"', block)
            title = (
                self._clean(title_m.group(1))
                if title_m
                else path.split("/")[-1].replace("_", " ")
            )
            if self._blocked(title):
                continue
            pic_m = re.search(r'data-src="(https?://[^"]+)"', block)
            dur_m = re.search(r'class="duration">\s*([^<]+)</span>', block)
            seen.add(path)
            items.append(
                {
                    "vod_id": host + path,
                    "vod_name": title,
                    "vod_pic": pic_m.group(1) if pic_m else "",
                    "vod_remarks": (
                        site_name
                        + " "
                        + (self._clean(dur_m.group(1)) if dur_m else "")
                    ).strip(),
                }
            )
            if len(items) >= 60:
                break
        return items

    def _parse_porntrex(self, page_html):
        items, seen = [], set()
        for block in (page_html or "").split("video-item")[1:]:
            m = re.search(
                r'href="(https://www\.porntrex\.com/video/\d+/[^"]+)"', block
            )
            if not m or m.group(1) in seen:
                continue
            url = m.group(1)
            alt_m = re.search(r'alt="([^"]+)"', block)
            title = (
                self._clean(alt_m.group(1))
                if alt_m
                else url.rstrip("/").split("/")[-1].replace("-", " ")
            )
            if self._blocked(title):
                continue
            pic_m = re.search(
                r'data-src="((?://|https?://)[^"]+\.(?:jpg|webp)[^"]*)"', block
            )
            pic = self._pic(pic_m.group(1) if pic_m else "")
            dur_m = re.search(r'class="duration[^"]*">\s*([^<]+)<', block)
            seen.add(url)
            items.append(
                {
                    "vod_id": url,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": (
                        "Porntrex "
                        + (self._clean(dur_m.group(1)) if dur_m else "")
                    ).strip(),
                }
            )
            if len(items) >= 60:
                break
        return items

    def _parse_ph(self, page_html):
        items, seen = [], set()
        for block in (page_html or "").split("pcVideoListItem")[1:]:
            m = re.search(
                r'href="(/view_video\.php\?viewkey=[^"]+)"[^>]*title="([^"]+)"',
                block,
            )
            if not m:
                m2 = re.search(
                    r'href="(/view_video\.php\?viewkey=[^"]+)"', block
                )
                if not m2:
                    continue
                path, title = m2.group(1), ""
            else:
                path, title = m.group(1), self._clean(m.group(2))
            path = path.replace("&amp;", "&")
            if path in seen:
                continue
            if not title:
                alt = re.search(r'alt="([^"]+)"', block)
                title = self._clean(alt.group(1)) if alt else "Pornhub"
            if self._blocked(title):
                continue
            pic_m = re.search(r'<img[^>]+src="(https?://[^"]+)"', block)
            pic = (
                pic_m.group(1).replace("&amp;", "&") if pic_m else ""
            )
            dur_m = re.search(r'class="duration">\s*([^<]+)<', block)
            seen.add(path)
            items.append(
                {
                    "vod_id": "https://www.pornhub.com" + path,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": (
                        "Pornhub "
                        + (self._clean(dur_m.group(1)) if dur_m else "")
                    ).strip(),
                }
            )
            if len(items) >= 60:
                break
        return items
