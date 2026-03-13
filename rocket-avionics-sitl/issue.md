# 編譯與執行問題與解決方案

本文記錄 Rocket Avionics SITL 專案開發過程中遇到的編譯／連結／執行問題與對應解法。

---

## 1. 編譯錯誤：`unknown type name 'size_t'`

**現象：**
```text
firmware/src/main.c:95:10: error: unknown type name 'size_t'
   95 |     for (size_t i = 0; i < sizeof(Telemetry_t); i++)
```

**原因：**  
裸機環境使用 `-nostdlib`，未包含標準標頭時 `size_t` 未定義。

**解決方案：**
- 在 `main.c` 頂端加入 `#include <stddef.h>`，或
- 將迴圈變數改為 `unsigned int`，並以 `(unsigned int)sizeof(Telemetry_t)` 比較，避免依賴 `size_t`。

---

## 2. 連結錯誤：`undefined reference to '__aeabi_fcmplt'` / `__aeabi_fcmpgt'`

**現象：**
```text
undefined reference to `__aeabi_fcmplt'
undefined reference to `__aeabi_fcmpgt'
Unknown destination type (ARM/Thumb) in firmware/src/main.o
dangerous relocation: unsupported relocation
```

**原因：**  
Cortex-M3 無硬體浮點單元，編譯器對 `float` 比較會產生軟體浮點輔助函式（如 `__aeabi_fcmplt`）。使用 `-nostdlib` 時未連結 `libgcc`，且部分環境（如 Homebrew arm-none-eabi + ld）對 Thumb 與 libgcc 的處理可能不相容，導致連結失敗。

**解決方案：**  
改為**定點整數**運算，完全避免浮點與 libgcc 依賴：

- 電壓：`uint16_t`，單位 0.01V（例：1200 = 12.00V），臨界值 `BATT_CRITICAL = 1050`
- 加速度：`int16_t`，單位 0.01G（例：200 = 2.0G），`ACCEL_LIFTOFF = 200`、`ACCEL_FAULT_MAX = 2000`
- 遙測封包格式改為 `int16_t accel_z; uint16_t voltage; uint32_t state; uint16_t crc`（10 位元組）
- Python 端同步改為 `struct "<hHIH">` 解碼，並以 `/100.0` 換算為浮點供測試使用

---

## 3. 執行錯誤：`Address already in use`（port 5555）

**現象：**
```text
qemu-system-arm: -serial tcp:127.0.0.1:5555,server,nowait: Failed to find an available port: Address already in use
could not connect serial device to character backend 'tcp:127.0.0.1:5555,server,nowait'
make: *** [qemu] Error 1
```

**原因：**  
本機 5555 已被佔用（例如先前執行的 `python simulation/avionics_sim.py` 或未關閉的 QEMU 仍在使用該 port）。

**解決方案：**
- 關閉佔用 5555 的程式後再執行 `make qemu`，或
- 查詢並結束佔用 process，例如：
  ```bash
  lsof -i :5555
  kill <PID>
  ```
- 若需同時跑模擬器與 QEMU，可修改 Makefile 與測試腳本改用不同 port（例如 5556）。

---

## Todo（後續可做）

- [ ] 可選：支援從環境變數或參數指定 UART port（如 `AVIONICS_PORT=5556 make qemu`）
- [ ] 可選：在 README 註明「執行 QEMU 前請確認 5555 未被佔用」
- [ ] 可選：加入 `make qemu-kill` 目標，自動結束佔用 5555 的 process（需依平台調整指令）
- [ ] 靜態分析：在 Makefile 整合 cppcheck 或 MISRA 檢查
- [ ] CI：GitHub Actions 編譯韌體並執行 Python 測試（需在 CI 中啟動 QEMU 或僅跑 Python 模擬器測試）
