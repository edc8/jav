# coding=utf-8
"""GetAV CatVodSpider — evidence from getav.co public JSON API only."""

import json
import urllib.parse
from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    def getDependence(self): return []
    def homeVideoContent(self): return {'list': []}
    def init(self, extend=""):
        self.host = "https://getav.co"
        self.api = "https://getav.co/api"
        self.img = "https://static.worldstatic.com"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Referer": "https://getav.co/",
        }
        # type_id → query params (proved via /api/movies)
        self.special = {
            "latest": {"sort": "uploadDate"},
            "hot": {"sort": "views"},
            "uc": {"uc": "1"},
            "4k": {"is4k": "1"},
            "sub": {"hasSubtitle": "1"},
        }
        self.special_names = {
            "latest": "最新",
            "hot": "热门",
            "uc": "无码",
            "4k": "4K",
            "sub": "字幕",
        }

    def homeContent(self, filter):
        classes = [
            {"type_id": k, "type_name": v} for k, v in self.special_names.items()
        ]
        try:
            data = self._json(f"{self.api}/genres?locale=zh")
            for g in (data.get("data") or {}).get("genres") or []:
                gid = str(g.get("id") or "")
                name = g.get("originalName") or g.get("name") or gid
                if gid:
                    classes.append({"type_id": f"g_{gid}", "type_name": name})
        except Exception:
            pass
        return {"class": classes}

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "latest")
        pg = str(pg or "1")
        params = {"page": pg, "limit": "24"}
        if tid in self.special:
            params.update(self.special[tid])
        elif tid.startswith("g_"):
            params["genre"] = tid[2:]
        else:
            params["genre"] = tid
        data = self._json(f"{self.api}/movies", params)
        d = data.get("data") or {}
        items = [self._card(m) for m in (d.get("movies") or [])]
        total = int(d.get("total") or 0)
        limit = int(d.get("limit") or 24)
        pagecount = int(d.get("totalPages") or 1)
        return {
            "list": items,
            "page": int(pg),
            "pagecount": max(pagecount, 1),
            "limit": limit,
            "total": total,
        }

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"list": [], "page": 1, "pagecount": 1, "limit": 24, "total": 0}
        params = {"q": key, "page": str(pg or "1"), "limit": "24"}
        data = self._json(f"{self.api}/search", params)
        d = data.get("data") or {}
        items = [self._card(m) for m in (d.get("movies") or [])]
        total = int(d.get("total") or d.get("actualTotal") or 0)
        limit = int(d.get("limit") or 24)
        pagecount = int(d.get("totalPages") or d.get("actualTotalPages") or 1)
        return {
            "list": items,
            "page": int(pg or 1),
            "pagecount": max(pagecount, 1),
            "limit": limit,
            "total": total,
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vid = str(ids[0]).strip()
        data = self._json(f"{self.api}/movies/{urllib.parse.quote(vid)}")
        m = data.get("data") or {}
        if not m:
            return {"list": [{"vod_id": vid, "vod_name": vid, "vod_pic": "", "vod_play_from": "GetAV", "vod_play_url": "播放$https://getav.co/"}]}

        vod = self._card(m)
        flags = []
        urls = []

        sources = sorted(
            m.get("videoSources") or [],
            key=lambda x: int(x.get("priority") or 0),
            reverse=True,
        )
        for s in sources:
            url = s.get("url") or ""
            if not url:
                continue
            name = self._src_name(s.get("type") or "")
            flags.append(name)
            urls.append(f"{name}${url}")

        for i, mag in enumerate(m.get("magnets") or []):
            link = mag.get("link") or ""
            if not link:
                continue
            size = mag.get("size") or ""
            label = f"磁力{i + 1}"
            if size:
                label += f"({size})"
            flags.append(label)
            urls.append(f"{label}${link}")

        if not flags:
            for key in ("localM3u8Path", "localM3u8PathUc", "localM3u8PathCn", "localM3u8Path4k"):
                u = m.get(key)
                if u:
                    flags.append("默认")
                    urls.append(f"默认${u}")
                    break

        vod["vod_play_from"] = "$$$".join(flags) if flags else "GetAV"
        vod["vod_play_url"] = "$$$".join(urls) if urls else ""

        stars = [s.get("name") for s in (m.get("stars") or []) if s.get("name")]
        genres = [
            g.get("originalName") or g.get("name")
            for g in (m.get("genres") or [])
            if g
        ]
        director = (m.get("director") or {}).get("name") or ""
        producer = (m.get("producer") or {}).get("name") or ""
        publisher = (m.get("publisher") or {}).get("name") or ""

        vod["vod_actor"] = " / ".join(stars)
        vod["vod_director"] = director
        vod["vod_area"] = "日本"
        vod["type_name"] = " / ".join([x for x in genres if x][:8])
        vod["vod_year"] = (m.get("date") or "")[:10]
        parts = []
        if producer:
            parts.append(f"片商: {producer}")
        if publisher:
            parts.append(f"发行: {publisher}")
        plot = m.get("plot") or m.get("description") or ""
        if plot:
            parts.append(plot)
        vod["vod_content"] = "\n".join(parts)
        return {"list": [vod]}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if "$" in url and not url.startswith("http") and not url.startswith("magnet:"):
            url = url.split("$", 1)[-1].strip()
        header = {
            "User-Agent": self.headers["User-Agent"],
            "Referer": "https://getav.co/",
            "Origin": "https://getav.co",
        }
        parse = 0 if (".m3u8" in url or ".mp4" in url or url.startswith("magnet:")) else 1
        return {"parse": parse, "url": url, "header": header}

    # ---- helpers (evidence-only mapping) ----

    def _card(self, m):
        vid = str(m.get("id") or "")
        title = m.get("title") or vid
        pic = m.get("img") or ""
        if not pic:
            local = m.get("localImg") or ""
            if local:
                pic = local if local.startswith("http") else self.img + local
        remarks = []
        dur = m.get("durationFormatted") or ""
        if dur:
            remarks.append(str(dur).split(".")[0])
        views = m.get("views") or m.get("viewCount")
        if views is not None:
            try:
                v = int(views)
                remarks.append(f"{v / 10000:.1f}万" if v >= 10000 else f"{v}播放")
            except Exception:
                pass
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": " · ".join(remarks),
        }

    def _src_name(self, stype):
        mapping = {
            "uc-ltx_1080p": "无码1080P",
            "uc-ltx_720p": "无码720P",
            "uc-ltx_480p": "无码480P",
            "uc-ltx_240p": "无码240P",
            "raw_1080p": "有码1080P",
            "raw_720p": "有码720P",
            "raw_480p": "有码480P",
            "raw_240p": "有码240P",
        }
        return mapping.get(str(stype), str(stype) or "在线")

    def _json(self, url, params=None):
        if params:
            qs = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
            url = f"{url}?{qs}" if "?" not in url else f"{url}&{qs}"
        text = self._fetch(url)
        if not text:
            return {}
        try:
            return json.loads(text)
        except Exception:
            return {}

    def _fetch(self, url):
        try:
            if hasattr(self, "fetch"):
                r = self.fetch(url, headers=self.headers)
                if isinstance(r, bytes):
                    return r.decode("utf-8", errors="ignore")
                if isinstance(r, str):
                    return r
                if hasattr(r, "text"):
                    return r.text
                if hasattr(r, "content"):
                    c = r.content
                    return c.decode("utf-8", errors="ignore") if isinstance(c, bytes) else str(c)
        except Exception:
            pass
        try:
            import requests

            r = requests.get(url, headers=self.headers, timeout=8)
            r.raise_for_status()
            return r.text
        except Exception:
            pass
        try:
            import urllib.request

            req = urllib.request.Request(url, headers=self.headers)
            with urllib.request.urlopen(req, timeout=8) as resp:
                return resp.read().decode("utf-8", errors="ignore")
        except Exception:
            return ""


if __name__ == "__main__":
    sp = Spider()
    sp.init()
    print("HOME", json.dumps(sp.homeContent(False), ensure_ascii=False)[:400])
    cat = sp.categoryContent("latest", "1", False, {})
    print("CAT p1", len(cat["list"]), cat["list"][0]["vod_id"] if cat["list"] else None, "pagecount", cat["pagecount"])
    cat2 = sp.categoryContent("latest", "2", False, {})
    print("CAT p2", cat2["list"][0]["vod_id"] if cat2["list"] else None)
    se = sp.searchContent("START-695", False, "1")
    print("SEARCH", se["total"], se["list"][0]["vod_id"] if se["list"] else None)
    det = sp.detailContent(["START-695"])
    vod = det["list"][0] if det["list"] else {}
    print("DETAIL from", vod.get("vod_play_from", "")[:80])
    play_url = (vod.get("vod_play_url") or "").split("$$$")[0]
    uid = play_url.split("$", 1)[-1] if "$" in play_url else play_url
    pl = sp.playerContent("无码1080P", uid, [])
    print("PLAYER parse", pl.get("parse"), "url start", (pl.get("url") or "")[:60])