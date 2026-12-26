# -*- coding: utf-8 -*-
# FongMi Python Spider for https://boutiquefire.xyz (MacCMS)
# Verified: category list, detail/play page player_aaaa encrypt=1 (url-encoded m3u8)
# Search endpoint returns system tip — treated as disabled

import json
import re
from urllib.parse import quote, unquote, urljoin

from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    def init(self, extend=""):
        self.host = "https://boutiquefire.xyz"
        self.headers = {
            "User-Agent": self.net.getUserAgent(),
            "Referer": self.host + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        self.timeout = 15000
        self.page_size = 48
        # verified public type ids from homepage nav
        self.classes = [
            {"type_id": "20", "type_name": "国产视频"},
            {"type_id": "21", "type_name": "中文字幕"},
        ]

    def homeContent(self, filter):
        return {"class": list(self.classes)}

    def homeVideoContent(self):
        # homepage lists recent items; reuse type 20 page 1
        return self.categoryContent("20", "1", False, {})

    def categoryContent(self, tid, pg, filter, extend):
        pg = str(pg or "1")
        tid = str(tid or "").strip()
        if not tid:
            return self.page([], pg, self.page_size, 0)

        if pg == "1":
            path = f"/index.php/vod/type/id/{tid}.html"
        else:
            path = f"/index.php/vod/type/id/{tid}/page/{pg}.html"
        html = self._get_html(urljoin(self.host, path))
        if not html:
            return self.page([], pg, self.page_size, 0)

        items = self._parse_list(html)
        total = self._parse_total(html)
        if total is None:
            # fallback: if full page, assume more pages exist
            total = (int(pg) - 1) * self.page_size + len(items)
            if len(items) >= self.page_size:
                total += self.page_size
        return self.page(items, pg, self.page_size, total)

    def searchContent(self, key, quick, pg="1"):
        # Site returns 系统提示 for search routes; ajax suggest reports feature closed.
        # Keep method for host compatibility; return empty list.
        return self.page([], pg, self.page_size, 0)

    def detailContent(self, ids):
        result = []
        for raw in ids:
            vid = str(raw).strip()
            if not vid:
                continue
            # Prefer detail page; fall back to play page
            html = self._get_html(urljoin(self.host, f"/index.php/vod/detail/id/{vid}.html"))
            if not html:
                html = self._get_html(
                    urljoin(self.host, f"/index.php/vod/play/id/{vid}/sid/1/nid/1.html")
                )
            if not html:
                result.append({"vod_id": vid, "vod_name": vid, "vod_play_from": "", "vod_play_url": ""})
                continue

            name = self._first(
                re.findall(r'class="title[^"]*"[^>]*>([^<]+)<', html)
                + re.findall(r"<h2[^>]*>([^<]+)</h2>", html)
                + re.findall(r"<title>([^<]+)</title>", html)
            )
            if name:
                name = re.split(r"详情|在线播放|第\d+集|\s*-\s*好莱", name)[0].strip()
            pic = self._abs_url(self._first(
                re.findall(r"/upload/vod/[^\"'\s>]+\.(?:jpg|jpeg|png|webp)", html)
            ))
            # single source verified: sid/nid on play links
            play_links = re.findall(
                r"/index\.php/vod/play/id/%s/sid/(\d+)/nid/(\d+)\.html" % re.escape(vid),
                html,
            )
            if not play_links:
                play_links = [("1", "1")]

            # de-dupe preserving order
            seen = set()
            episodes = []
            for sid, nid in play_links:
                key = (sid, nid)
                if key in seen:
                    continue
                seen.add(key)
                ep_name = f"第{nid}集" if len(play_links) > 1 else "正片"
                ep_id = f"{vid}|{sid}|{nid}"
                episodes.append(f"{ep_name}${ep_id}")

            result.append({
                "vod_id": vid,
                "vod_name": name or vid,
                "vod_pic": pic or "",
                "vod_play_from": "默认",
                "vod_play_url": "#".join(episodes),
            })
        return {"list": result}

    def playerContent(self, flag, id, vipFlags):
        parts = str(id or "").split("|")
        if len(parts) != 3:
            # allow bare video id
            vid, sid, nid = str(id), "1", "1"
        else:
            vid, sid, nid = parts[0], parts[1], parts[2]

        path = f"/index.php/vod/play/id/{vid}/sid/{sid}/nid/{nid}.html"
        html = self._get_html(urljoin(self.host, path))
        if not html:
            return {"parse": 0, "url": "", "msg": "播放页获取失败"}

        data = self._parse_player(html)
        if not data:
            return {"parse": 0, "url": "", "msg": "未找到 player_aaaa"}

        url = str(data.get("url") or "").strip()
        encrypt = data.get("encrypt")
        try:
            encrypt = int(encrypt)
        except Exception:
            encrypt = 0

        if encrypt == 1:
            url = unquote(url)
        elif encrypt == 2:
            try:
                import base64
                url = unquote(base64.b64decode(url).decode("utf-8", "ignore"))
            except Exception:
                pass

        if not url:
            return {"parse": 0, "url": "", "msg": "空播放地址"}

        header = {
            "User-Agent": self.headers["User-Agent"],
            "Referer": self.host + "/",
        }
        return {"parse": 0, "url": url, "header": header}

    def destroy(self):
        pass

    # ----- helpers -----

    def _get_html(self, url):
        try:
            resp = self.net.req(
                url,
                {
                    "headers": self.headers,
                    "timeout": self.timeout,
                    "callTimeout": self.timeout,
                },
            )
            if resp.get("error"):
                return ""
            code = resp.get("code")
            if code is not None and int(code) >= 400:
                return ""
            content = resp.get("content")
            if content is None:
                return ""
            if isinstance(content, bytes):
                return content.decode("utf-8", "ignore")
            return str(content)
        except Exception:
            return ""

    def _parse_list(self, html):
        items = []
        seen = set()
        # Prefer per-card blocks used by this template
        blocks = re.split(r'class="video-elem"', html)
        for block in blocks[1:]:
            ids = re.findall(r"/index\.php/vod/play/id/(\d+)/sid/\d+/nid/\d+\.html", block)
            if not ids:
                continue
            vid = ids[0]
            if vid in seen:
                continue
            name = self._first(re.findall(r'class="title[^"]*"[^>]*>([^<]+)<', block))
            if not name:
                name = self._first(re.findall(r">([^<]{4,120})</a>", block))
            pic = self._first(re.findall(r"background-image:\s*url\(['\"]?([^'\"]+)['\"]?\)", block))
            if not name:
                continue
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": name.strip(),
                "vod_pic": self._abs_url(pic),
            })
        if items:
            return items

        # fallback: title links only
        for m in re.finditer(
            r'href="/index\.php/vod/play/id/(\d+)/sid/\d+/nid/\d+\.html"[^>]*>([^<]{2,120})<',
            html,
        ):
            vid, name = m.group(1), m.group(2).strip()
            if not name or vid in seen:
                continue
            seen.add(vid)
            items.append({"vod_id": vid, "vod_name": name, "vod_pic": ""})
        return items

    def _parse_total(self, html):
        m = re.search(r"共计\s*(\d+)\s*个视频", html)
        if m:
            return int(m.group(1))
        pages = [int(x) for x in re.findall(r"/page/(\d+)\.html", html)]
        if pages:
            return max(pages) * self.page_size
        return None

    def _parse_player(self, html):
        m = re.search(r"player_aaaa\s*=\s*(\{.*?})\s*</script>", html, re.S)
        if not m:
            m = re.search(r"player_aaaa\s*=\s*(\{[^;]+})", html)
        if not m:
            return None
        try:
            return json.loads(m.group(1))
        except Exception:
            return None

    def _abs_url(self, path):
        if not path:
            return ""
        path = path.strip().strip("'\"")
        if path.startswith("//"):
            return "https:" + path
        if path.startswith("http"):
            return path
        return urljoin(self.host, path)

    @staticmethod
    def _first(seq):
        for x in seq:
            if x and str(x).strip():
                return str(x).strip()
        return ""
