import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import random
from urllib.parse import urljoin, quote
import warnings
import re
from datetime import datetime
import os

warnings.filterwarnings('ignore', category=DeprecationWarning)

class SuumoLandScraper:
    def __init__(self, area_keyword):
        """
        初期化（土地情報取得用）
        :param area_keyword: 検索エリア（例：世田谷区下馬）
        """
        self.area_keyword = area_keyword
        self.base_url = "https://suumo.jp"

        # 土地検索URLを生成
        self.search_url = self.generate_search_url(area_keyword)

        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0'
        ]
        self.properties = []

    def generate_search_url(self, area_keyword):
        """
        エリアキーワードから土地検索URLを生成
        :param area_keyword: 検索エリア（例：世田谷区下馬）
        :return: 検索URL
        """
        # 日本語をURLエンコード
        encoded_keyword = quote(area_keyword)

        # Suumoの土地検索URL（bs=030が土地を示す）
        search_url = f"https://suumo.jp/jj/bukken/ichiran/JJ010FJ001/?ar=030&bs=030&fw={encoded_keyword}"

        return search_url

    def get_headers(self):
        """ランダムなUser-Agentを返す"""
        return {
            'User-Agent': random.choice(self.user_agents),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'ja,en-US;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        }

    def build_search_url(self, page=1):
        """検索URLを構築（ページネーション対応）"""
        if page > 1:
            if '?' in self.search_url:
                return f"{self.search_url}&page={page}"
            else:
                return f"{self.search_url}?page={page}"
        return self.search_url

    def get_property_list_page(self, url):
        """物件一覧ページを取得"""
        try:
            response = requests.get(url, headers=self.get_headers(), timeout=10)
            response.encoding = response.apparent_encoding

            if response.status_code == 200:
                return BeautifulSoup(response.content, 'html.parser')
            else:
                print(f"ページ取得エラー: ステータスコード {response.status_code}")
                return None
        except Exception as e:
            print(f"リクエストエラー: {e}")
            return None

    def extract_property_links(self, soup):
        """物件詳細ページのリンクを抽出"""
        links = []
        try:
            property_units = soup.find_all('div', class_='property_unit')

            print(f"  [リンク抽出] property_unit要素: {len(property_units)}件")

            for unit in property_units:
                link_tag = unit.find('a', href=True)
                if link_tag:
                    href = link_tag.get('href', '')
                    if href and not href.startswith('#') and not href.startswith('javascript'):
                        detail_url = urljoin(self.base_url, href)
                        if detail_url not in links:
                            links.append(detail_url)

            if not links:
                print(f"  [リンク抽出] property_unitで見つからず、h2/h3タグを探索...")

                for tag in ['h2', 'h3']:
                    headers = soup.find_all(tag, class_=lambda x: x and 'property' in str(x).lower())
                    for header in headers:
                        link = header.find('a', href=True)
                        if link:
                            href = link.get('href', '')
                            if href and not href.startswith('#'):
                                detail_url = urljoin(self.base_url, href)
                                if detail_url not in links:
                                    links.append(detail_url)

        except Exception as e:
            print(f"  [エラー] リンク抽出エラー: {e}")

        return links

    def extract_property_details(self, url):
        """物件詳細ページから情報を抽出（土地用）"""
        try:
            time.sleep(random.uniform(1.5, 3.0))

            soup = self.get_property_list_page(url)
            if not soup:
                return None

            # 所在地を取得
            address = self.extract_address(soup)

            # 物件名を所在地から生成（都道府県を除外）
            property_name = self.generate_property_name(address)

            # 沿線・駅情報とバスフラグを取得
            station_info, bus_flag = self.extract_station(soup)

            # 土地面積を取得
            land_area = self.extract_land_area(soup)

            property_data = {
                'snapshot_date': datetime.now().strftime('%Y-%m-%d'),
                '物件名': property_name,
                '販売価格': self.extract_price(soup),
                '土地面積': land_area,
                '所在地': address,
                '沿線・駅': station_info,
                'バスフラグ': bus_flag,
                '徒歩分数': self.classify_walk_time(station_info),
                '物件詳細URL': url
            }

            return property_data

        except Exception as e:
            print(f"詳細抽出エラー ({url}): {e}")
            return None

    def generate_property_name(self, address):
        """所在地から物件名を生成（都道府県を除外）"""
        if not address:
            return None

        try:
            prefectures = [
                '北海道',
                '青森県', '岩手県', '宮城県', '秋田県', '山形県', '福島県',
                '茨城県', '栃木県', '群馬県', '埼玉県', '千葉県', '東京都', '神奈川県',
                '新潟県', '富山県', '石川県', '福井県', '山梨県', '長野県', '岐阜県', '静岡県', '愛知県',
                '三重県', '滋賀県', '京都府', '大阪府', '兵庫県', '奈良県', '和歌山県',
                '鳥取県', '島根県', '岡山県', '広島県', '山口県',
                '徳島県', '香川県', '愛媛県', '高知県',
                '福岡県', '佐賀県', '長崎県', '熊本県', '大分県', '宮崎県', '鹿児島県', '沖縄県'
            ]

            for prefecture in prefectures:
                if address.startswith(prefecture):
                    property_name = address[len(prefecture):]
                    return property_name.strip()

            return address

        except Exception as e:
            print(f"    ✗ 物件名生成エラー: {e}")
            return address

    def convert_price_to_number(self, price_text):
        """価格テキストを数値に変換（範囲表記対応）"""
        try:
            # 不要な文字を削除
            price_text = re.sub(r'\[.*?\]', '', price_text)
            price_text = re.sub(r'\(.*?\)', '', price_text)

            # 範囲表記がある場合は最初の価格のみを取得
            if '～' in price_text or '〜' in price_text:
                price_text = re.split('[～〜]', price_text)[0].strip()

            price_text = price_text.replace('円', '').replace(',', '').strip()

            total = 0

            # 「億」の処理
            if '億' in price_text:
                oku_match = re.search(r'(\d+(?:\.\d+)?)億', price_text)
                if oku_match:
                    oku_value = float(oku_match.group(1))
                    total += oku_value * 100000000
                    price_text = price_text.replace(oku_match.group(0), '')

            # 「万」の処理
            if '万' in price_text:
                man_match = re.search(r'(\d+(?:\.\d+)?)万', price_text)
                if man_match:
                    man_value = float(man_match.group(1))
                    total += man_value * 10000
                    price_text = price_text.replace(man_match.group(0), '')

            # 残りの数値（円単位）
            remaining = re.sub(r'[^\d.]', '', price_text)
            if remaining:
                total += float(remaining)

            return int(total)

        except Exception as e:
            print(f"    ✗ 価格変換エラー ({price_text}): {e}")
            return None

    def extract_price(self, soup):
        """価格を抽出して数値に変換"""
        try:
            raw_price = None

            price_elem = soup.find('span', class_='price') or \
                        soup.find('div', class_='price') or \
                        soup.find('dd', class_='property_view_note-list--value_price')

            if price_elem:
                raw_price = price_elem.get_text(strip=True)

            if not raw_price:
                tables = soup.find_all('table')
                for table in tables:
                    rows = table.find_all('tr')
                    for row in rows:
                        th = row.find('th')
                        if th:
                            th_text = th.get_text(strip=True)
                            if '価格' in th_text or '販売価格' in th_text:
                                td = row.find('td')
                                if td:
                                    raw_price = td.get_text(strip=True)
                                    break
                    if raw_price:
                        break

            if raw_price:
                return self.convert_price_to_number(raw_price)

        except Exception as e:
            print(f"    ✗ 価格抽出エラー: {e}")

        return None

    def extract_address(self, soup):
        """住所を抽出"""
        try:
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    th = row.find('th')
                    if th and '所在地' in th.get_text():
                        td = row.find('td')
                        if td:
                            return td.get_text(strip=True)

            dls = soup.find_all('dl')
            for dl in dls:
                dt = dl.find('dt')
                if dt and '所在地' in dt.get_text():
                    dd = dl.find('dd')
                    if dd:
                        return dd.get_text(strip=True)

            address_pattern = r'(東京都|神奈川県|埼玉県|千葉県)[^\[]+(?:\[|$)'
            page_text = soup.get_text()
            match = re.search(address_pattern, page_text)
            if match:
                return match.group(0).replace('[', '').strip()

        except:
            pass
        return None

    def extract_land_area(self, soup):
        """土地面積を抽出（m²のみ、坪表記は除外）"""
        try:
            for tag_name in ['span', 'p', 'div']:
                elements = soup.find_all(tag_name)
                for elem in elements:
                    text = elem.get_text(strip=True)
                    keywords = ['土地面積', '敷地面積']

                    for keyword in keywords:
                        if keyword in text:
                            pattern1 = rf'{keyword}\s*(\d+\.?\d*)\s*(?:m²|m2|㎡)'
                            match = re.search(pattern1, text)
                            if match:
                                value = match.group(1)
                                result = f"{value}m²"
                                return result

                            keyword_index = text.find(keyword)
                            if keyword_index != -1:
                                after_keyword = text[keyword_index + len(keyword):]
                                pattern2 = r'(\d+\.?\d*)\s*(?:m²|m2|㎡)'
                                match = re.search(pattern2, after_keyword[:100])
                                if match:
                                    value = match.group(1)
                                    result = f"{value}m²"
                                    return result

            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    th = row.find('th')
                    if th:
                        th_text = th.get_text(strip=True)
                        if '土地面積' in th_text or '敷地面積' in th_text:
                            td = row.find('td')
                            if td:
                                value = td.get_text(strip=True)
                                if value and value != '-':
                                    match = re.search(r'(\d+\.?\d*)\s*(?:m²|m2|㎡)', value)
                                    if match:
                                        num = match.group(1)
                                        return f"{num}m²"

            dls = soup.find_all('dl')
            for dl in dls:
                dts = dl.find_all('dt')
                dds = dl.find_all('dd')
                for dt, dd in zip(dts, dds):
                    dt_text = dt.get_text(strip=True)
                    if '土地面積' in dt_text or '敷地面積' in dt_text:
                        value = dd.get_text(strip=True)
                        if value and value != '-':
                            match = re.search(r'(\d+\.?\d*)\s*(?:m²|m2|㎡)', value)
                            if match:
                                num = match.group(1)
                                return f"{num}m²"

        except Exception as e:
            print(f"    ✗ 土地面積抽出エラー: {e}")

        return None

    def extract_area_number(self, area_text):
        """面積テキストから数値を抽出（m²のみ、坪は除外）"""
        if not area_text:
            return None

        try:
            match = re.search(r'(\d+\.?\d*)\s*(?:m²|m2|㎡)', str(area_text))
            if match:
                return float(match.group(1))
        except:
            pass

        return None

    def convert_m2_to_tsubo(self, area_m2):
        """m²を坪に変換"""
        if not area_m2 or area_m2 <= 0:
            return None

        try:
            tsubo = area_m2 / 3.30579
            return round(tsubo, 2)
        except:
            return None

    def calculate_unit_price(self, price, land_area_tsubo):
        """坪単価を計算（異常値チェック付き）"""
        if not price or not land_area_tsubo or land_area_tsubo <= 0:
            return None

        try:
            unit_price = price / land_area_tsubo

            MAX_UNIT_PRICE = 10000000
            MIN_UNIT_PRICE = 100000

            if unit_price > MAX_UNIT_PRICE:
                print(f"    ⚠ 異常値検出（高額）: {unit_price:,.0f}円/坪 → 除外")
                return None

            if unit_price < MIN_UNIT_PRICE:
                print(f"    ⚠ 異常値検出（低額）: {unit_price:,.0f}円/坪 → 除外")
                return None

            return int(unit_price)
        except:
            return None

    def format_station_info(self, raw_text):
        """交通情報を整形（バス対応版）"""
        try:
            has_bus = False
            formatted_stations = []

            station_pattern = r'「([^」]+)」'
            stations = re.findall(station_pattern, raw_text)

            if not stations:
                return (raw_text, 'N')

            for station_name in stations:
                station_index = raw_text.find(f'「{station_name}」')
                if station_index == -1:
                    continue

                after_station = raw_text[station_index + len(f'「{station_name}」'):]

                next_station_match = re.search(r'「[^」]+」', after_station)
                if next_station_match:
                    after_station = after_station[:next_station_match.start()]

                bus_info = None
                walk_info = None

                bus_match = re.search(r'バス\s*(\d+)分', after_station)
                if bus_match:
                    has_bus = True
                    bus_minutes = bus_match.group(1)

                    bus_stop_match = re.search(r'バス\s*\d+分\s*([^\s歩]+)', after_station)
                    if bus_stop_match:
                        bus_stop = bus_stop_match.group(1)
                        bus_info = f"バス{bus_minutes}分{bus_stop}"
                    else:
                        bus_info = f"バス{bus_minutes}分"

                walk_match = re.search(r'(?:歩|徒歩)\s*(\d+)分', after_station)
                if walk_match:
                    walk_minutes = walk_match.group(1)
                    walk_info = f"徒歩{walk_minutes}分"

                station_info_parts = [station_name]
                if bus_info:
                    station_info_parts.append(bus_info)
                if walk_info:
                    station_info_parts.append(walk_info)

                formatted_stations.append(' '.join(station_info_parts))

            result = ' / '.join(formatted_stations)
            bus_flag = 'Y' if has_bus else 'N'

            return (result, bus_flag)

        except Exception as e:
            print(f"    ✗ 交通情報整形エラー: {e}")
            return (raw_text, 'N')

    def extract_station(self, soup):
        """沿線・駅情報を抽出（バスフラグ対応版）"""
        try:
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    th = row.find('th')
                    if th:
                        th_text = th.get_text(strip=True)
                        if any(keyword in th_text for keyword in ['交通', '沿線', 'アクセス', '最寄駅']):
                            td = row.find('td')
                            if td:
                                value = td.get_text(strip=True)
                                if value and value != '-':
                                    station_info, bus_flag = self.format_station_info(value)
                                    return (station_info, bus_flag)

            dls = soup.find_all('dl')
            for dl in dls:
                dts = dl.find_all('dt')
                dds = dl.find_all('dd')
                for dt, dd in zip(dts, dds):
                    dt_text = dt.get_text(strip=True)
                    if any(keyword in dt_text for keyword in ['交通', '沿線', 'アクセス', '最寄駅']):
                        value = dd.get_text(strip=True)
                        if value and value != '-':
                            station_info, bus_flag = self.format_station_info(value)
                            return (station_info, bus_flag)

            page_text = soup.get_text()
            station_pattern = r'「([^」]+)」\s*(?:歩|徒歩|バス)?\s*(\d+)分'
            match = re.search(station_pattern, page_text)
            if match:
                station_name = match.group(1)
                minutes = match.group(2)
                if 'バス' in page_text[max(0, match.start() - 10):match.end()]:
                    return (f"{station_name} バス{minutes}分", 'Y')
                else:
                    return (f"{station_name} 徒歩{minutes}分", 'N')

        except Exception as e:
            print(f"    ✗ 交通情報抽出エラー: {e}")

        return (None, 'N')

    def classify_walk_time(self, station_info):
        """沿線・駅情報から徒歩分数を抽出して分類"""
        if not station_info:
            return None

        try:
            walk_pattern = r'徒歩\s*(\d+)分'
            walk_times = re.findall(walk_pattern, station_info)

            if not walk_times:
                return None

            walk_minutes = [int(t) for t in walk_times]
            min_walk_time = min(walk_minutes)

            if min_walk_time <= 5:
                return '5分以内'
            elif min_walk_time <= 10:
                return '10分以内'
            elif min_walk_time <= 15:
                return '15分以内'
            elif min_walk_time <= 20:
                return '20分以内'
            elif min_walk_time <= 25:
                return '25分以内'
            elif min_walk_time <= 30:
                return '30分以内'
            else:
                return 'その他'

        except Exception as e:
            print(f"    ✗ 徒歩分数分類エラー: {e}")
            return None

    def has_next_page(self, soup):
        """次のページが存在するか確認"""
        try:
            next_link = soup.find('a', rel='next') or \
                       soup.find('a', string='次へ') or \
                       soup.find('a', class_='pagination-next')
            return next_link is not None
        except:
            return False

    def scrape(self, max_pages=10):
        """スクレイピング実行"""
        print(f"エリア「{self.area_keyword}」の土地情報を取得開始...")

        page = 1
        while page <= max_pages:
            print(f"\n{'='*60}")
            print(f"--- {page}ページ目を処理中 ---")
            print(f"{'='*60}")

            search_url = self.build_search_url(page)
            print(f"URL: {search_url}")

            soup = self.get_property_list_page(search_url)
            if not soup:
                break

            title = soup.find('title')

            if title and 'エラー' in title.get_text():
                print("❌ エラーページに到達しました。処理を終了します。")
                break

            property_links = self.extract_property_links(soup)
            print(f"\n✓ {len(property_links)}件の物件を発見")

            if len(property_links) == 0:
                print("⚠️ 物件が見つかりませんでした。最終ページの可能性があります。")
                break

            for idx, link in enumerate(property_links, 1):
                print(f"\n  [{idx}/{len(property_links)}] 取得中...")
                property_data = self.extract_property_details(link)
                if property_data:
                    self.properties.append(property_data)
                    print(f"    ✓ 完了")
                    price = property_data.get('販売価格')
                    if price:
                        print(f"      価格: {price:,}円")
                    else:
                        print(f"      価格: N/A")
                    print(f"      土地面積: {property_data.get('土地面積', 'N/A')}")
                    print(f"      交通: {property_data.get('沿線・駅', 'N/A')}")
                else:
                    print(f"    ✗ データ取得失敗")

            if not self.has_next_page(soup):
                print("\n最終ページに到達しました")
                break

            page += 1
            print(f"\n次のページまで待機中...")
            time.sleep(random.uniform(2.0, 4.0))

        print(f"\n{'='*60}")
        print(f"✓ 合計 {len(self.properties)} 件の土地情報を取得しました")
        print(f"{'='*60}")

    def save_to_csv(self):
        """CSVファイルに保存（Output_landフォルダ）"""
        if not self.properties:
            print("保存するデータがありません")
            return

        df = pd.DataFrame(self.properties)

        df['土地面積_m2'] = df['土地面積'].apply(self.extract_area_number)
        df['土地面積（坪）'] = df['土地面積_m2'].apply(self.convert_m2_to_tsubo)

        df['坪単価（円/坪）'] = df.apply(
            lambda row: self.calculate_unit_price(row['販売価格'], row['土地面積（坪）'])
            if pd.notna(row['販売価格']) and pd.notna(row['土地面積（坪）']) else None,
            axis=1
        )

        print(f"\n重複チェック前: {len(df)}件")

        duplicate_columns = ['販売価格', '土地面積（坪）', '所在地']
        df_deduplicated = df.drop_duplicates(subset=duplicate_columns, keep='first')

        removed_count = len(df) - len(df_deduplicated)
        print(f"重複除外: {removed_count}件")
        print(f"重複チェック後: {len(df_deduplicated)}件")

        if removed_count > 0:
            print(f"\n除外された重複物件:")
            duplicates = df[df.duplicated(subset=duplicate_columns, keep='first')]
            for idx, row in duplicates.iterrows():
                price = f"{row['販売価格']:,.0f}円" if pd.notna(row['販売価格']) else 'N/A'
                land_area = f"{row['土地面積（坪）']:.2f}坪" if pd.notna(row['土地面積（坪）']) else 'N/A'
                print(f"  - {row['物件名']} | 価格:{price} | 土地:{land_area} | {row['所在地']}")

        df = df_deduplicated

        columns_order = [
            'snapshot_date',
            '物件名',
            '販売価格',
            '土地面積',
            '土地面積（坪）',
            '坪単価（円/坪）',
            '所在地',
            '沿線・駅',
            '徒歩分数',
            'バスフラグ',
            '物件詳細URL'
        ]

        existing_columns = [col for col in columns_order if col in df.columns]
        df = df[existing_columns]

        output_dir = 'Output_land'
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            print(f"\n'{output_dir}' フォルダを作成しました")

        snapshot_date = datetime.now().strftime('%Y%m%d')
        filename = f"{snapshot_date}_land_{self.area_keyword.replace(' ', '_')}.csv"

        filepath = os.path.join(output_dir, filename)

        df.to_csv(filepath, index=False, encoding='utf-8-sig')
        print(f"\n✓ {filepath} に保存しました")

        print(f"\n取得データのサマリー:")
        print(f"  総件数: {len(df)}")
        print(f"  データ取得日: {df['snapshot_date'].iloc[0] if len(df) > 0 else 'N/A'}")
        print(f"  カラム: {', '.join(df.columns)}")

        for col in df.columns:
            non_null = df[col].notna().sum()
            rate = (non_null / len(df)) * 100
            print(f"  {col}: {non_null}件 ({rate:.1f}%)")

        if '販売価格' in df.columns and df['販売価格'].notna().sum() > 0:
            print(f"\n販売価格統計:")
            print(f"  最小: {df['販売価格'].min():,.0f}円")
            print(f"  最大: {df['販売価格'].max():,.0f}円")
            print(f"  平均: {df['販売価格'].mean():,.0f}円")
            print(f"  中央値: {df['販売価格'].median():,.0f}円")

        if '土地面積（坪）' in df.columns and df['土地面積（坪）'].notna().sum() > 0:
            print(f"\n土地面積統計:")
            print(f"  最小: {df['土地面積（坪）'].min():.2f}坪")
            print(f"  最大: {df['土地面積（坪）'].max():.2f}坪")
            print(f"  平均: {df['土地面積（坪）'].mean():.2f}坪")
            print(f"  中央値: {df['土地面積（坪）'].median():.2f}坪")

        if '坪単価（円/坪）' in df.columns and df['坪単価（円/坪）'].notna().sum() > 0:
            print(f"\n坪単価統計:")
            print(f"  最小: {df['坪単価（円/坪）'].min():,.0f}円/坪")
            print(f"  最大: {df['坪単価（円/坪）'].max():,.0f}円/坪")
            print(f"  平均: {df['坪単価（円/坪）'].mean():,.0f}円/坪")
            print(f"  中央値: {df['坪単価（円/坪）'].median():,.0f}円/坪")

        if '徒歩分数' in df.columns and df['徒歩分数'].notna().sum() > 0:
            print(f"\n徒歩分数の分布:")
            walk_time_counts = df['徒歩分数'].value_counts().sort_index()
            for category, count in walk_time_counts.items():
                rate = (count / len(df)) * 100
                print(f"  {category}: {count}件 ({rate:.1f}%)")

"""
# 実行例
if __name__ == "__main__":
    areas = [
        "杉並区"
        ,"目黒区"
        ,"品川区"
    ]

    for area in areas:
        scraper = SuumoLandScraper(area_keyword=area)
        scraper.scrape(max_pages=5)
        scraper.save_to_csv()
"""