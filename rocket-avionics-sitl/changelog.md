# 更新日誌 (Changelog)

本專案之問題解決紀錄與待辦，對應 `issue.md` 內容。

---

## 已解決問題 (Solved)

### 編譯：`size_t` 未定義
- **現象**：裸機編譯時 `unknown type name 'size_t'`。
- **處理**：改為使用 `unsigned int` 迴圈變數，或加入 `#include <stddef.h>`。

### 連結：軟體浮點符號未定義
- **現象**：`undefined reference to '__aeabi_fcmplt'` / `__aeabi_fcmpgt'`，部分環境與 libgcc 不相容。
- **處理**：韌體改為定點整數（電壓 0.01V、加速度 0.01G），不再使用浮點與 libgcc。

### 執行：port 5555 被佔用
- **現象**：`make qemu` 時 `Address already in use`。
- **處理**：先關閉佔用 5555 的程式，或以 `lsof -i :5555` / `kill <PID>` 釋放 port。

### 測試：對 QEMU 連線時失敗
- **現象**：test_00 只收到二進位遙測、test_03 送 'X' 後仍為 ARMED、test_01 在舊 QEMU 上為 EMERGENCY。
- **處理**：test_00 改為接受「開機字串或合法遙測」；test_03 送 'X' 後丟一包再取一包再斷言；test_01 若非 IDLE 則 skip 並提示重啟 QEMU。

---

## 已知／注意事項 (Issues)

- 韌體**無「回到 IDLE」指令**，QEMU 一旦進入 ARMED/EMERGENCY 會持續保持，若需驗證「初始 IDLE」請重啟 QEMU。
- 執行 `make qemu` 前請確認 **5555 未被佔用**（如 Python 模擬器或前一次 QEMU）。

---

## Todo（後續可做）

- [ ] 可選：支援環境變數指定 UART port（如 `AVIONICS_PORT=5556 make qemu`）。
- [ ] 可選：README 註明「執行 QEMU 前請確認 5555 未被佔用」。
- [ ] 可選：`make qemu-kill` 自動結束佔用 5555 的 process（依平台調整）。
- [ ] 靜態分析：Makefile 整合 cppcheck 或 MISRA 檢查。
- [ ] CI：GitHub Actions 編譯韌體並執行 Python 測試（啟動 QEMU 或僅跑 Python 模擬器）。
