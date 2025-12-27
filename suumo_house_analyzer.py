import pandas as pd
import os
import glob
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime
import numpy as np

class SuumoDataAnalyzer:
    def __init__(self, input_dir='output', output_dir='analysis'):
        """
        初期化
        :param input_dir: CSVファイルが格納されているフォルダ
        :param output_dir: 分析結果の出力先フォルダ
        """
        self.input_dir = input_dir
        self.output_dir = output_dir
        self.df_master = None

        # 出力フォルダを作成
        self.create_output_dirs()

    def create_output_dirs(self):
        """出力フォルダを作成"""
        dirs = [
            self.output_dir,
            os.path.join(self.output_dir, 'city'),
            os.path.join(self.output_dir, 'area'),
            os.path.join(self.output_dir, 'data')
        ]

        for dir_path in dirs:
            if not os.path.exists(dir_path):
                os.makedirs(dir_path)
                print(f"'{dir_path}' フォルダを作成しました")

    def load_and_merge_csvs(self):
        """outputフォルダ内の全CSVを読み込んで統合"""
        print("\n" + "="*60)
        print("CSVファイルの読み込みと統合")
        print("="*60)

        # outputフォルダ内の全CSVファイルを取得
        csv_files = glob.glob(os.path.join(self.input_dir, '*.csv'))

        if not csv_files:
            print(f"エラー: '{self.input_dir}' フォルダにCSVファイルが見つかりません")
            return None

        print(f"\n{len(csv_files)}個のCSVファイルを発見:")
        for csv_file in csv_files:
            print(f"  - {os.path.basename(csv_file)}")

        # 全CSVを読み込んで結合
        df_list = []
        for csv_file in csv_files:
            try:
                df = pd.read_csv(csv_file, encoding='utf-8-sig')
                df_list.append(df)
                print(f"  ✓ {os.path.basename(csv_file)}: {len(df)}件")
            except Exception as e:
                print(f"  ✗ {os.path.basename(csv_file)}: エラー - {e}")

        if not df_list:
            print("エラー: 読み込めるCSVファイルがありませんでした")
            return None

        # 全データを結合
        df_all = pd.concat(df_list, ignore_index=True)
        print(f"\n統合後の総件数: {len(df_all)}件")

        return df_all

    def process_duplicates_and_sold(self, df):
        """重複処理と売却済判定"""
        print("\n" + "="*60)
        print("重複処理と売却済判定")
        print("="*60)

        # snapshot_dateを日付型に変換
        df['snapshot_date'] = pd.to_datetime(df['snapshot_date'])

        # 重複判定用のキー（販売価格、土地面積（坪）、建物面積、築年月、所在地）
        duplicate_keys = ['販売価格', '土地面積（坪）', '建物面積_m2', '築年月', '所在地']

        # 重複がある場合、最も古い日付のデータを残す
        print(f"\n重複チェック前: {len(df)}件")

        # 日付でソート（古い順）
        df_sorted = df.sort_values('snapshot_date')

        # 重複を削除（最初=最も古いものを残す）
        df_dedup = df_sorted.drop_duplicates(subset=duplicate_keys, keep='first')

        print(f"重複除外後: {len(df_dedup)}件")
        print(f"除外された重複: {len(df) - len(df_dedup)}件")

        # 売却済判定
        # 最新のスナップショット日付を取得
        latest_date = df['snapshot_date'].max()
        print(f"\n最新のスナップショット日付: {latest_date.strftime('%Y-%m-%d')}")

        # 最新日付のデータに存在する物件のキーを取得
        latest_df = df[df['snapshot_date'] == latest_date]
        latest_keys = set(latest_df[duplicate_keys].apply(tuple, axis=1))

        # 売却済フラグを追加
        df_dedup['売却済'] = df_dedup.apply(
            lambda row: 'N' if tuple(row[duplicate_keys]) in latest_keys else 'Y',
            axis=1
        )

        sold_count = (df_dedup['売却済'] == 'Y').sum()
        print(f"\n売却済物件: {sold_count}件")
        print(f"販売中物件: {len(df_dedup) - sold_count}件")

        return df_dedup

    def extract_city_and_area(self, df):
        """所在地からCity（市区）とArea（町名）を抽出"""
        print("\n" + "="*60)
        print("City・Area情報の抽出")
        print("="*60)

        def parse_address(address):
            """
            所在地を解析してCityとAreaを抽出

            例: 東京都世田谷区下馬３
            → City: 世田谷区, Area: 世田谷区下馬

            例: 神奈川県川崎市宮前区初山
            → City: 川崎市宮前区, Area: 川崎市宮前区初山
            """
            if not address or pd.isna(address):
                return None, None

            import re

            # 都道府県を除去
            prefectures = ['北海道', '青森県', '岩手県', '宮城県', '秋田県', '山形県', '福島県',
                          '茨城県', '栃木県', '群馬県', '埼玉県', '千葉県', '東京都', '神奈川県',
                          '新潟県', '富山県', '石川県', '福井県', '山梨県', '長野県', '岐阜県',
                          '静岡県', '愛知県', '三重県', '滋賀県', '京都府', '大阪府', '兵庫県',
                          '奈良県', '和歌山県', '鳥取県', '島根県', '岡山県', '広島県', '山口県',
                          '徳島県', '香川県', '愛媛県', '高知県', '福岡県', '佐賀県', '長崎県',
                          '熊本県', '大分県', '宮崎県', '鹿児島県', '沖縄県']

            address_without_pref = address
            for pref in prefectures:
                if address.startswith(pref):
                    address_without_pref = address[len(pref):]
                    break

            # City（市区）を抽出
            # パターン1: ○○市○○区 (例: 川崎市宮前区)
            match = re.match(r'([^市]+市[^区]+区)', address_without_pref)
            if match:
                city = match.group(1)
                # Area: City + 町名
                area_match = re.match(r'([^市]+市[^区]+区[^０-９0-9]+)', address_without_pref)
                area = area_match.group(1) if area_match else city
                return city, area

            # パターン2: ○○区 (例: 世田谷区)
            match = re.match(r'([^区]+区)', address_without_pref)
            if match:
                city = match.group(1)
                # Area: City + 町名
                area_match = re.match(r'([^区]+区[^０-９0-9]+)', address_without_pref)
                area = area_match.group(1) if area_match else city
                return city, area

            # パターン3: ○○市 (例: 横浜市)
            match = re.match(r'([^市]+市)', address_without_pref)
            if match:
                city = match.group(1)
                # Area: City + 町名
                area_match = re.match(r'([^市]+市[^０-９0-9]+)', address_without_pref)
                area = area_match.group(1) if area_match else city
                return city, area

            return None, None

        # CityとAreaを抽出
        df[['City', 'Area']] = df['所在地'].apply(
            lambda x: pd.Series(parse_address(x))
        )

        # 統計情報を表示
        city_counts = df['City'].value_counts()
        print(f"\nCity数: {len(city_counts)}")
        print("\nCity別物件数（上位10件）:")
        for city, count in city_counts.head(10).items():
            print(f"  {city}: {count}件")

        area_counts = df['Area'].value_counts()
        print(f"\nArea数: {len(area_counts)}")
        print("\nArea別物件数（上位10件）:")
        for area, count in area_counts.head(10).items():
            print(f"  {area}: {count}件")

        return df

    def calculate_land_value_ratio(self, df):
        """土地値比率を計算"""
        # 土地値 = 土地坪単価 × 土地面積（坪）
        df['土地値'] = df['土地坪単価（円/坪）'] * df['土地面積（坪）']
        # 土地値比率 = 土地値 / 販売価格
        df['土地値比率'] = df['土地値'] / df['販売価格']
        return df

    def save_master_data(self, df):
        """マスターデータを保存"""
        output_path = os.path.join(self.output_dir, 'data', 'master_data.csv')
        df.to_csv(output_path, index=False, encoding='utf-8-sig')
        print(f"\n✓ マスターデータを保存: {output_path}")

        # 売却済データのみを抽出して保存
        df_sold = df[df['売却済'] == 'Y']
        if len(df_sold) > 0:
            sold_path = os.path.join(self.output_dir, 'data', 'sold_properties.csv')
            df_sold.to_csv(sold_path, index=False, encoding='utf-8-sig')
            print(f"✓ 売却済データを保存: {sold_path} ({len(df_sold)}件)")

    def create_visualizations(self, df):
        """可視化を作成"""
        print("\n" + "="*60)
        print("可視化の作成")
        print("="*60)

        # 日本語フォント設定
        plt.rcParams['font.sans-serif'] = ['MS Gothic', 'Hiragino Sans', 'DejaVu Sans']
        plt.rcParams['axes.unicode_minus'] = False

        df_active = df[df['売却済'] == 'N'].copy()

        # 1. City別の詳細可視化
        self.create_city_visualizations(df_active)

        # 2. Area別の詳細可視化
        self.create_area_visualizations(df_active)

        # 3. Area間の比較Boxplot（販売価格）
        self.create_area_comparison_visualizations(df_active)

    def _plot_dist_with_boxplot(self, data, ax_box, ax_hist, title, xlabel):
        """Boxplot(上)とHistogram(下)をセットで描画する内部メソッド"""
        # データのクリーニング（欠損値除去）
        clean_data = data.dropna()
        if len(clean_data) == 0:
            return

        median = clean_data.median()
        mean = clean_data.mean()

        # 1. Boxplot (上部)
        sns.boxplot(x=clean_data, ax=ax_box, orient='h',
                    showmeans=True,
                    meanprops={"marker":"o", "markerfacecolor":"white", "markeredgecolor":"black", "markersize":"6"})
        ax_box.set(xlabel='')
        ax_box.set_title(title)
        ax_box.grid(True, alpha=0.3)

        # 2. Histogram (下部)
        sns.histplot(clean_data, ax=ax_hist, kde=True, color='skyblue', edgecolor='black')

        # 中央値に縦線
        ax_hist.axvline(median, color='red', linestyle='--', linewidth=2, label=f'Median: {median:,.0f}')
        # 平均値に点線
        ax_hist.axvline(mean, color='green', linestyle=':', linewidth=2, label=f'Mean: {mean:,.0f}')

        ax_hist.set_xlabel(xlabel)
        ax_hist.set_ylabel('Frequency')
        ax_hist.legend()
        ax_hist.grid(True, alpha=0.3)

    def create_city_visualizations(self, df):
        """City別の可視化（土地坪単価、販売価格、土地値比率と築年数のScatter）"""
        print("\n[City別可視化]")
        cities = df['City'].dropna().unique()

        for city in cities:
            df_city = df[df['City'] == city]
            if len(df_city) < 3: continue
            print(f"  ✓ {city}: {len(df_city)}件")

            # 3カラム × 2行の構成
            fig, axes = plt.subplots(2, 3, figsize=(20, 10),
                                     gridspec_kw={'height_ratios': [2, 8]})

            fig.suptitle(f'City: {city} - Market Analysis', fontsize=18)

            # 左側：土地坪単価
            self._plot_dist_with_boxplot(
                df_city['土地坪単価（円/坪）'], axes[0, 0], axes[1, 0],
                'Land Unit Price Distribution', 'Yen / Tsubo'
            )

            # 中央：販売価格
            self._plot_dist_with_boxplot(
                df_city['販売価格'], axes[0, 1], axes[1, 1],
                'Sales Price Distribution', 'Yen'
            )

            # 右側：土地値比率と築年数のScatterplot
            axes[0, 2].axis('off')  # 上部は使用しない

            # 有効なデータのみ抽出
            df_scatter = df_city.dropna(subset=['築年数', '土地値比率'])

            if len(df_scatter) > 0:
                axes[1, 2].scatter(df_scatter['築年数'], df_scatter['土地値比率'],
                                  alpha=0.6, s=50, edgecolors='black', linewidth=0.5)
                axes[1, 2].set_xlabel('Building Age (Years)')
                axes[1, 2].set_ylabel('Land Value Ratio')
                axes[1, 2].set_title('Land Value Ratio vs Building Age')
                axes[1, 2].grid(True, alpha=0.3)

                # 土地値比率を0-1の範囲に制限（外れ値対策）
                axes[1, 2].set_ylim(0, min(1.5, df_scatter['土地値比率'].quantile(0.99)))
            else:
                axes[1, 2].text(0.5, 0.5, 'No Data Available',
                               ha='center', va='center', transform=axes[1, 2].transAxes)

            plt.tight_layout(rect=[0, 0.03, 1, 0.95])
            safe_filename = city.replace('/', '_').replace('\\', '_')
            output_path = os.path.join(self.output_dir, 'city', f'{safe_filename}.png')
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            plt.close()

    def create_area_visualizations(self, df):
        """Area別の可視化（土地値比率と販売価格のDistribution）"""
        print("\n[Area別可視化]")
        areas = df['Area'].dropna().unique()

        for area in areas:
            df_area = df[df['Area'] == area]
            if len(df_area) < 3: continue
            print(f"  ✓ {area}: {len(df_area)}件")

            # 2カラム(土地値比率, 販売価格) × 2行(Box, Hist)
            fig, axes = plt.subplots(2, 2, figsize=(16, 10),
                                     sharex='col',
                                     gridspec_kw={'height_ratios': [2, 8]})

            fig.suptitle(f'Area: {area} - Market Analysis', fontsize=18)

            # 左側：土地値比率
            self._plot_dist_with_boxplot(
                df_area['土地値比率'], axes[0, 0], axes[1, 0],
                'Land Value Ratio Distribution', 'Ratio'
            )

            # 右側：販売価格
            self._plot_dist_with_boxplot(
                df_area['販売価格'], axes[0, 1], axes[1, 1],
                'Sales Price Distribution', 'Yen'
            )

            plt.tight_layout(rect=[0, 0.03, 1, 0.95])
            safe_filename = area.replace('/', '_').replace('\\', '_')
            output_path = os.path.join(self.output_dir, 'area', f'{safe_filename}.png')
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            plt.close()

    def create_area_comparison_visualizations(self, df):
        """City内でのArea別比較Boxplot（販売価格・全エリア表示・中央値順・横向き）"""
        print("\n[Area別比較可視化 (販売価格 / 全エリア / Sorted by Median / Horizontal)]")
        cities = df['City'].dropna().unique()

        for city in cities:
            df_city = df[df['City'] == city].copy()
            # 販売価格が有効なデータのみ
            df_city = df_city.dropna(subset=['販売価格'])

            # 全エリアを取得
            all_areas = df_city['Area'].dropna().unique()
            num_displayed = len(all_areas)

            if num_displayed == 0: continue

            # 1. 中央値が高い順に全エリアを並び替え
            sorted_areas_by_median = (
                df_city.groupby('Area')['販売価格']
                .median()
                .sort_values(ascending=False)
                .index
            )

            # 2. エリア数に応じてグラフの縦サイズを動的に決定
            dynamic_height = max(6, num_displayed * 0.45)
            plt.figure(figsize=(14, dynamic_height))

            # 横向きBoxplot
            sns.boxplot(
                data=df_city,
                x='販売価格',
                y='Area',
                order=sorted_areas_by_median,
                showmeans=True,
                color='lightblue',
                orient='h',
                medianprops={'color': 'black', 'linewidth': 2},
                meanprops={"marker": "o", "markerfacecolor": "white", "markeredgecolor": "black", "markersize": "6"}
            )

            # 統計量を取得
            stats = df_city.groupby('Area')['販売価格'].agg(
                median='median',
                count='count',
                q4='max'
            )

            # 中央値の実数をQ4の横に表示
            for i, area in enumerate(sorted_areas_by_median):
                m_val = stats.loc[area, 'median']
                q4_val = stats.loc[area, 'q4']

                plt.text(
                    q4_val, i, f' {m_val/10000:,.0f}万',
                    ha='left', va='center',
                    color='red', fontweight='bold', fontsize=9
                )

            plt.title(f'Sales Price Comparison: {city} (All {num_displayed} Areas)', fontsize=16, pad=20)
            plt.xlabel('Sales Price (Yen) - Red values = Median')
            plt.ylabel('')

            # Y軸：全エリア名 + 件数
            new_labels = [f'{area} ({int(stats.loc[area, "count"])}件)' for area in sorted_areas_by_median]
            plt.yticks(range(num_displayed), new_labels, fontsize=9)

            plt.grid(True, axis='x', alpha=0.3)
            plt.margins(x=0.15)

            # 保存
            safe_filename = city.replace('/', '_').replace('\\', '_')
            output_path = os.path.join(self.output_dir, 'city', f'{safe_filename}_area_comp_all_median_h.png')
            plt.tight_layout()
            plt.savefig(output_path, dpi=150)
            plt.close()

    def run_analysis(self):
        """分析を実行"""
        print("\n" + "="*60)
        print("Suumo データ分析開始")
        print("="*60)

        # 1. CSVファイルを読み込んで統合
        df_all = self.load_and_merge_csvs()
        if df_all is None:
            return

        # 2. 重複処理と売却済判定
        df_processed = self.process_duplicates_and_sold(df_all)

        # 3. City・Area情報を抽出
        df_final = self.extract_city_and_area(df_processed)

        # 4. 土地値比率を計算
        df_final = self.calculate_land_value_ratio(df_final)

        # 5. マスターデータを保存
        self.save_master_data(df_final)

        # 6. 可視化を作成
        self.create_visualizations(df_final)

        print("\n" + "="*60)
        print("分析完了")
        print("="*60)
        print(f"\n出力先: {self.output_dir}/")
        print(f"  - data/master_data.csv: 統合マスターデータ")
        print(f"  - data/sold_properties.csv: 売却済物件データ")
        print(f"  - city/: City別グラフ")
        print(f"  - area/: Area別グラフ")

        self.df_master = df_final
        return df_final


# 実行例
if __name__ == "__main__":
    # 分析を実行
    analyzer = SuumoDataAnalyzer(input_dir='output', output_dir='analysis')
    df_master = analyzer.run_analysis()

    # マスターデータの確認
    if df_master is not None:
        print("\n" + "="*60)
        print("マスターデータサマリー")
        print("="*60)
        print(f"総件数: {len(df_master)}")
        print(f"販売中: {(df_master['売却済'] == 'N').sum()}件")
        print(f"売却済: {(df_master['売却済'] == 'Y').sum()}件")
        print(f"\nCity数: {df_master['City'].nunique()}")
        print(f"Area数: {df_master['Area'].nunique()}")