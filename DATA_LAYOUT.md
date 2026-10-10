# Data layout（suumo_scraping）

## 置き場

| 用途 | iCloud パス | コード側の見え方 |
|---|---|---|
| 土地スクレイピング結果 | `04_products/suumo_scraping/output/land/` | `Output_land/` |
| 土地分析結果 | `04_products/suumo_scraping/output/analysis_land/` | `analysis_land/` |
| 住宅スクレイピング結果 | `04_products/suumo_scraping/output/house/` | `output/` |
| 住宅分析結果 | `04_products/suumo_scraping/output/analysis_house/` | `analysis/` |
| 追加入力（任意） | `04_products/suumo_scraping/input/` | （必要なら参照） |

コードは相対パス `Output_land` / `analysis_land` / `output` / `analysis` を使う。  
symlink で iCloud を参照する。

## セットアップ

```bash
bash scripts/link_icloud_data.sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
