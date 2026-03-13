# QEMU 使用說明

本專案使用 QEMU 模擬 ARM Cortex-M3（Stellaris LM3S6965）以執行航電韌體，無需實體開發板即可驗證邏輯與測試腳本。

---

## 環境需求

- **QEMU**：`qemu-system-arm`（macOS：`brew install qemu`）
- **工具鏈**：`arm-none-eabi-gcc`（macOS：`brew install arm-none-eabi-gcc`）

---

## 基本流程

### 1. 編譯韌體
```bash
cd rocket-avionics-sitl
make
```
產出 `avionics.elf`、`avionics.bin`，並顯示記憶體使用量。

### 2. 啟動 QEMU（模擬器）
```bash
make qemu
```
- 會執行：`qemu-system-arm -M lm3s6965evb -nographic -kernel avionics.elf -serial tcp:127.0.0.1:5555,server,nowait`
- 韌體開機後會印出 `AVIONICS_SYSTEM_BOOT_OK`，並持續經由**虛擬 UART** 送出遙測（TCP 5555）。
- 若要離開：在 QEMU 監控提示 `(qemu)` 下輸入 `quit` 或按 Ctrl+A 再按 X。

### 3. 執行自動測試（另開終端）
```bash
python3 tests/autotest_suite.py
```
測試會連線至 `127.0.0.1:5555`，送指令（A / X 等）並檢查遙測與狀態。

---

## 參數說明

| 參數 | 說明 |
|------|------|
| `-M lm3s6965evb` | 模擬 Stellaris LM3S6965 開發板（Cortex-M3） |
| `-nographic` | 不開圖形視窗，使用主控台 |
| `-kernel avionics.elf` | 將韌體載入為 kernel（等同燒錄後從 reset 執行） |
| `-serial tcp:127.0.0.1:5555,server,nowait` | 虛擬 UART 轉成 TCP server，port 5555，不阻塞啟動 |

---

## 常見問題

### Port 5555 已被佔用
- **錯誤**：`Failed to find an available port: Address already in use`
- **處理**：關閉佔用 5555 的程式（例如先前的 QEMU 或 `python simulation/avionics_sim.py`），或查詢並結束 process：
  ```bash
  lsof -i :5555
  kill <PID>
  ```

### 測試連線失敗
- 請先在本機執行 `make qemu`，再在**另一終端**執行 `python3 tests/autotest_suite.py`。
- 若 5555 被防火牆或其它設定阻擋，請確認只在本機連線 `127.0.0.1:5555`。

### 測試顯示「Expected IDLE (0), got state 3」
- 韌體沒有「回到 IDLE」的指令，QEMU 若曾收過 `X` 會一直維持 EMERGENCY。
- 請關閉目前 QEMU，重新執行 `make qemu` 再跑一次測試。

---

## 進階：QEMU 監控

執行 `make qemu` 後，若未使用 `-nographic` 的簡化用法，可透過 monitor 下指令（本專案目前未開啟 monitor port，必要時可於 Makefile 加上 `-monitor telnet:127.0.0.1:4444,server,nowait` 後以 `telnet 127.0.0.1 4444` 連線）。常用指令例如：
- `quit`：結束 QEMU
- `info registers`：檢視 CPU 暫存器

---

## 參考

- 韌體與協定：見 `README.md`
- 編譯／連結問題：見 `issue.md`、`changelog.md`
