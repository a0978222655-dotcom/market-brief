# Market Brief 台美股晨報

台灣時間週一至週六 07:30 前提供晨報，週日保留最近一期。原網址 https://a0978222655-dotcom.github.io/market-brief/ 。

| 台灣時間 | 作業 |
| --- | --- |
| 05:37、06:32、07:12 | GitHub Actions 抓取收盤資料、補缺、檢查交易日期，發布到 Pages |
| 06:05、07:05 | 晨報研究排程核對消息、個股動因及缺漏，提交到同一份報告 |
| 05:30 至 08:00 | 網站前景每分鐘檢查是否有新版，選取歷史報告時暫停 |

時間是啟動目標。排程排隊、假日、來源晚公布或服務中斷可能延後更新。手動同步只讀取已發布報告。完整度取決於各區的查核狀態。

## 維護

- 安裝依賴後執行 `python -m unittest discover -s tests`。正式資料由 `python generate_report.py` 產生。
- 手動執行 Market Brief Pages 時，保留 test_data 勾選可測試抓取，取消勾選才會提交報告。一般推送僅發布現有檔案，包含 [collect] 的提交會執行採集。
- 時間使用 Asia/Taipei，區分台美交易日，台指夜盤依實際起始日比對。統一投信以資產明細的股票股數比較兩日差額。法人買賣超以官方股數換算張數，五檔觀察股從兩市法人各買超前三依張數取五。
- 只在指定的 13 檔美國股票都有同一交易日收盤時標示最大漲跌。ANT 為 Anthropic，SKHY 為美國掛牌的 SK hynix。事件原因與新聞交由研究排程查證。
- 保留日期索引與舊報告，資料缺漏不可填零。若 GitHub 發布成功但有 partial 或 missing，請檢視 Collect and validate market data 步驟及各區註記。
