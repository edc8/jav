# coding=utf-8
# 91热爆 - 蜂蜜标准重写 2026-12-29
# 探站: 新API https://api.yunpp.org/h5/v1 必须带 Origin/Referer https://rb.jnyk08.icu 否则 bad_origin
# /category 分类(slug) /content?cat={slug}&page= 列表 /search?wd= 搜索 /play?token={id} 详情(content.player.play 为播放token,直链拼法未确认)
import requests
from urllib.parse import quote
from base.spider import Spider as BaseSpider

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
SITE = "https://rb.jnyk08.icu"
API = "https://api.yunpp.org/h5/v1"

class Spider(BaseSpider):
    def getName(self):
        return "91热爆"
    def getDependence(self):
        return []
    def init(self, extend=""):
        self.headers = {"User-Agent": UA, "Origin": SITE, "Referer": SITE + "/"}
    def _get(self, path):
        try:
            r = requests.get(API + path, headers=self.headers, timeout=8)
            d = r.json()
            return d.get("data") if d.get("code") == 0 else None
        except Exception:
            return None
    def _items(self, lst):
        out = []
        for i in lst or []:
            if not i.get("id"):
                continue
            dur = i.get("duration") or 0
            rem = "%d:%02d" % (dur // 60, dur % 60) if dur else ""
            out.append({"vod_id": str(i["id"]), "vod_name": i.get("title", ""),
                        "vod_pic": i.get("cover", ""), "vod_remarks": rem})
        return out
    def homeContent(self, filter):
        cats = [{"type_id": "", "type_name": "推荐"}]
        data = self._get("/category")
        for c in data or []:
            if c.get("slug") and c.get("name"):
                cats.append({"type_id": c["slug"], "type_name": c["name"]})
        return {"class": cats[:40], "list": []}
    def homeVideoContent(self):
        data = self._get("/content?page=1") or {}
        return {"list": self._items(data.get("list"))}
    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        path = "/content?page=%d" % pg
        if tid:
            path += "&cat=" + quote(str(tid))
        data = self._get(path) or {}
        items = self._items(data.get("list"))
        return {"list": items, "page": pg, "pagecount": 99, "limit": 20, "total": 99 * 20}
    def detailContent(self, ids):
        vid = str(ids[0]) if isinstance(ids, list) and ids else str(ids or "0")
        data = self._get("/play?token=" + quote(vid)) or {}
        c = data.get("content") or {}
        name = c.get("original_title") or ("91热爆 " + vid)
        return {"list": [{
            "vod_id": vid, "vod_name": name,
            "vod_pic": c.get("cover_url_full") or c.get("cover_url") or "",
            "vod_remarks": "", "vod_actor": "", "vod_director": "", "vod_content": name,
            "vod_play_from": "播放", "vod_play_url": "播放$" + vid,
        }]}
    def searchContent(self, key, quick, pg="1"):
        data = self._get("/search?wd=" + quote(key)) or {}
        return {"list": self._items(data.get("list")), "page": int(pg or 1)}
    def playerContent(self, flag, id, vipFlags):
        # 直链拼法未确认: player.play 为数字token,站点JS未暴露m3u8拼法;先交站点播放页嗅探
        return {"parse": 1, "url": SITE + "/v/" + str(id),
                "header": {"User-Agent": UA, "Referer": SITE + "/"}}
