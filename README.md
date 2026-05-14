# 台灣機場氣象能見度 Netlify 版

這包檔案可以直接部署到 Netlify。

## 內容

- `index.html` / `style.css` / `app.js`：前端頁面
- `local_weather.json`：靜態備援資料，內含金門 RCBS、花蓮 RCYU 的舊資料
- `netlify/functions/update-weather.js`：Netlify Scheduled Function，每 20 分鐘更新資料
- `netlify/functions/weather.js`：前端讀取最新資料的 API
- `netlify/functions/update-now.js`：手動立即更新用，部署後可打開 `/.netlify/functions/update-now`
- `netlify/functions/shared-update.js`：共用抓資料邏輯
- `scraper.py`：Python 備援版本，給 GitHub Actions 或本機使用
- `.github/workflows/update.yml`：GitHub Actions 備援版

## Netlify 部署方式

1. 解壓縮後整包上傳到 GitHub repo，或直接拖到 Netlify 部署。
2. Netlify 會讀 `netlify.toml`。
3. 部署後先打開：

```text
/.netlify/functions/update-now
```

手動更新一次資料。

4. 首頁會從：

```text
/.netlify/functions/weather
```

讀取最新資料；如果 Netlify Function 尚未有資料，會自動 fallback 到 `local_weather.json`。

## 注意

Netlify Scheduled Functions 使用 UTC cron，`*/20 * * * *` 代表每 20 分鐘執行一次。若 AOAWS 當下無資料，會改用 AviationWeather；若兩邊都沒有，會保留前一次資料。
