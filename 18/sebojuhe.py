# -*- coding: utf-8 -*-
import sys
sys.path.append('..')
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider:
        pass


class Spider(_BaseSpider):
    def getDependence(self):
        return []
    def init(self, extend=""):
        self.base_url = 'http://api.hclyz.com:81/mf'

    def getName(self):
        return '色播聚合'

    def homeContent(self, filter):
        return {"class": [{"type_name": "色播聚合", "type_id": "/json.txt"}],
                "filters": {}}

    def homeVideoContent(self):
        return {"list": []}

    def _get_json(self, url):
        try:
            resp = self.fetch(url)
            data = resp.json()
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    @staticmethod
    def _num(value):
        try:
            return int(value)
        except Exception:
            return 0

    def _platforms(self):
        home = self._get_json(f'{self.base_url}/json.txt')
        data = (home.get("pingtai") or [])[1:]
        videos = []
        for item in sorted([d for d in data if isinstance(d, dict)],
                           key=lambda x: self._num(x.get('Number')), reverse=True):
            address = str(item.get('address') or '')
            if not address:
                continue
            pic = str(item.get('xinimg') or '').replace(
                "http://cdn.gcufbd.top/img/",
                "https://slink.ltd/https://raw.githubusercontent.com/fish2018/lib/refs/heads/main/imgs/")
            videos.append({
                "vod_id": "/" + address.lstrip('/'),
                "vod_name": str(item.get('title') or address),
                "vod_pic": pic,
                "vod_remarks": str(item.get('Number') or ''),
                "style": {"type": "rect", "ratio": 1.33},
            })
        return videos

    def categoryContent(self, tid, pg, filter, extend):
        videos = self._platforms()
        try:
            pg = max(1, int(pg))
        except Exception:
            pg = 1
        return {"page": pg, "pagecount": 1, "limit": len(videos),
                "total": len(videos), "list": videos}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vid = ids[0] if isinstance(ids, (list, tuple)) else ids
        data = self._get_json(f'{self.base_url}/{str(vid).lstrip("/")}')
        zhubo = data.get("zhubo") or []
        episodes = []
        for vod in zhubo:
            if not isinstance(vod, dict):
                continue
            address = str(vod.get('address') or '')
            if not address:
                continue
            title = str(vod.get('title') or '直播').replace('#', ' ').replace('$', ' ')
            episodes.append(f"{title}${address}")
        return {"list": [{
            "vod_id": str(vid),
            "vod_name": "色播聚合",
            "vod_pic": "",
            "vod_play_from": 'sebo',
            "vod_play_url": '#'.join(episodes),
            "vod_content": 'https://github.com/fish2018',
        }]}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or '').strip()
        videos = [v for v in self._platforms() if key in v["vod_name"]] if key else []
        return {"page": 1, "pagecount": 1, "limit": len(videos),
                "total": len(videos), "list": videos}

    def playerContent(self, flag, id, vipFlags):
        return {'parse': 0, 'url': id, 'header': {}}

    def isVideoFormat(self, url):
        return bool(url) and any(x in str(url).lower()
                                  for x in ('.m3u8', '.mp4', '.flv', '.ts'))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def localProxy(self, param):
        return [404, "text/plain", ""]
