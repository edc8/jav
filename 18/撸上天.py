import sys
sys.path.append('..')
from base.spider import Spider
import requests
import re
import html
from urllib.parse import urljoin

class Spider(Spider):
    def getDependence(self):
        return []
    def homeVideoContent(self):
        return {'list': []}
    def getName(self):
        return "lust12"

    def init(self, extend=""):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        })
        self.domains = ["https://lust63.cc"]
        self.home_url = self.domains[0]

    def checkDomain(self):
        for d in self.domains:
            try:
                r = self.session.get(d + "/", timeout=8, verify=False)
                if r.status_code == 200 and len(r.text) > 1000:
                    return d
            except:
                pass
        return self.domains[0]

    def fetch(self, url):
        try:
            r = self.session.get(url, headers=self.session.headers, timeout=8, verify=False)
            return r.text
        except:
            return ""

    def _parse_list(self, html_text):
        videos, seen = [], set()
        for m in re.finditer(r'<a[^>]+href="(/index\.php/vod/play/id/(\d+)\.html)"[^>]*>(.*?)</a>', html_text or "", re.S):
            href, vid, inner = m.groups()
            if vid in seen:
                continue
            img = re.search(r'<img[^>]+(?:data-original|data-src|src)="([^"]+)"[^>]*alt="([^"]*)"', inner, re.S)
            if img:
                pic, title = img.group(1), img.group(2)
            else:
                img2 = re.search(r'<img[^>]+alt="([^"]*)"[^>]*>', inner)
                title = img2.group(1) if img2 else re.sub(r'<[^>]+>', '', inner).strip()
                pic_m = re.search(r'<img[^>]+(?:data-original|data-src|src)="([^"]+)"', inner)
                pic = pic_m.group(1) if pic_m else ""
            title = html.unescape(title).strip()
            if not title:
                continue
            seen.add(vid)
            videos.append({"vod_id": vid, "vod_name": title, "vod_pic": pic, "vod_remarks": ""})
        return videos

    def homeContent(self, filter):
        return {"class": [{"type_id": "44", "type_name": "国产AV"}, {"type_id": "45", "type_name": "日本av"}, {"type_id": "46", "type_name": "欧美情色"}, {"type_id": "48", "type_name": "色情动漫"}, {"type_id": "47", "type_name": "中文字幕"}, {"type_id": "84", "type_name": "AI短剧"}, {"type_id": "57", "type_name": "麻豆传媒"}]}

    def categoryContent(self, tid, pg, filter, extend):
        if pg == "1":
            url = self.home_url + "/index.php/vod/type/id/" + tid + ".html"
        else:
            url = self.home_url + "/index.php/vod/type/id/" + tid + "/page/" + pg + ".html"
        html_text = self.fetch(url)
        videos = self._parse_list(html_text)
        total_match = re.search(r'href="/index\.php/vod/type/id/\d+/page/(\d+)\.html"[^>]*>[^<]*(?:末页|尾页|last)', html_text, re.S | re.I)
        total = int(total_match.group(1)) if total_match else int(pg)
        limit = len(videos) if videos else 20
        return {"page": int(pg), "pagecount": total, "limit": limit, "total": total * limit, "list": videos}

    def detailContent(self, ids):
        vid = ids[0]
        play_url = self.home_url + "/index.php/vod/play/id/" + vid + ".html"
        html_text = self.fetch(play_url)
        title = ""
        pic = ""
        desc = ""
        m3u8 = ""
        title_match = re.search(r'<title>(.*?)</title>', html_text, re.S | re.I)
        if title_match:
            raw = html.unescape(re.sub(r'<.*?>', '', title_match.group(1)).strip())
            for sep in ['|', '-', '_', '—']:
                if sep in raw:
                    raw = raw.split(sep)[0]
                    break
            title = raw.strip()
        pic_match = re.search(r'poster\s*=\s*["\']([^"\']+)["\']', html_text, re.S | re.I)
        if pic_match:
            pic = pic_match.group(1)
        if not pic:
            pic_match2 = re.search(r'src="(https://[^"]+\.(?:webp|jpg|jpeg|png)[^"]*)"', html_text, re.S)
            if pic_match2:
                pic = pic_match2.group(1)
        m3u8_match = re.search(r"const source\s*=\s*['\"]([^'\"]+\.m3u8)['\"]", html_text, re.S | re.I)
        if m3u8_match:
            m3u8 = m3u8_match.group(1)
        if not m3u8:
            m3u8_match2 = re.search(r'(https?://[^\s\"\']+\.m3u8)', html_text, re.S | re.I)
            if m3u8_match2:
                m3u8 = m3u8_match2.group(1)
        if not m3u8:
            m3u8_match3 = re.search(r'"url"\s*:\s*"([^"]+\.m3u8)"', html_text, re.S | re.I)
            if m3u8_match3:
                m3u8 = m3u8_match3.group(1)
        if not m3u8:
            m3u8_match4 = re.search(r'"url"\s*:\s*"([^"]+)"', html_text, re.S | re.I)
            if m3u8_match4:
                m3u8 = m3u8_match4.group(1)
        if not m3u8:
            m3u8_match5 = re.search(r'video[^>]*src="([^"]+)"', html_text, re.S | re.I)
            if m3u8_match5:
                m3u8 = m3u8_match5.group(1)
        if not m3u8:
            iframe_match = re.search(r'<iframe[^>]*src="([^"]+)"', html_text, re.S | re.I)
            if iframe_match:
                iframe_src = iframe_match.group(1)
                if iframe_src.startswith("http"):
                    iframe_html = self.fetch(iframe_src)
                    m3u8_match_iframe = re.search(r"const source\s*=\s*['\"]([^'\"]+\.m3u8)['\"]", iframe_html, re.S | re.I)
                    if m3u8_match_iframe:
                        m3u8 = m3u8_match_iframe.group(1)
                    if not m3u8:
                        m3u8_match_iframe2 = re.search(r'(https?://[^\s\"\']+\.m3u8)', iframe_html, re.S | re.I)
                        if m3u8_match_iframe2:
                            m3u8 = m3u8_match_iframe2.group(1)
        if not title:
            title = "视频" + vid
        m3u8 = m3u8.replace("\\/", "/")
        if m3u8.startswith("//"):
            m3u8 = "https:" + m3u8
        elif m3u8 and not m3u8.startswith("http"):
            m3u8 = urljoin(self.home_url, m3u8)
        vod_play_url = "第1集$" + (m3u8 if m3u8 else play_url)
        return {
            "list": [{
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": pic,
                "vod_content": desc,
                "vod_play_from": "lust12",
                "vod_play_url": vod_play_url
            }]
        }

    def searchContent(self, key, quick, pg="1"):
        url = self.home_url + "/index.php/vod/search.html?wd=" + requests.utils.quote(key)
        html_text = self.fetch(url)
        return {"list": self._parse_list(html_text)}

    def searchContentPage(self, key, quick, pg):
        return self.searchContent(key, quick, pg)

    def playerContent(self, flag, id, vipFlags):
        return {"parse": 0 if (".m3u8" in str(id) or ".mp4" in str(id)) else 1, "url": id, "header": "{\"User-Agent\":\"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36\",\"Referer\":\"" + self.home_url + "/\"}"}

    def localProxy(self, param):
        return [200, "video/MP2T", "", ""]

    def isVideoFormat(self, url):
        return ".m3u8" in url or ".mp4" in url

    def manualVideoCheck(self):
        return False
