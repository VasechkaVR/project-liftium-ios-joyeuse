# project liftium ios 16 for joyeuse

> **⚠️ WARNING / ПРЕДУПРЕЖДЕНИЕ**
>
> **EN:** Experimental and unofficial port of iOS 16.7.16 to Redmi Note 9 Pro (`joyeuse`). Use at your own risk; the author assumes no responsibility for hardware damage or data loss.
>
> **RU:** Экспериментальный неофициальный порт iOS 16.7.16 для Redmi Note 9 Pro (`joyeuse`). Используйте на свой страх и риск; автор не несет ответственности за повреждения устройства или потерю данных.

Forked from [maxexcloo/ios-joyeuse](https://github.com/maxexcloo/ios-joyeuse), based on [olaffx/ios-miatoll](https://github.com/olaffx/ios-miatoll) and [ios-sweet](https://github.com/dipa-studio/ios-sweet). Driver research and the iPadOS 18 reference port are credited to the **HackiOS** team; no iPadOS 18 offsets or protected userland/graphics files are changed here.

---

## Status

**EN:** The parent README reports SpringBoard with FT8756 touch, SweetMetal2 + Turnip graphics, USB Ethernet and Sileo; these are inherited reports, not device results produced or re-verified by this branch. The iPadOS 18 reference port's hardware results do not describe this iOS 16 tree. This checkout has the UFS-root backend for the existing `userdata` target and experimental WCN3990/modem patches; it does **not** yet contain the iPadOS 18 AW8624, PM6150 QG/charger, WLED/torch or ADSP/TAS2562 drivers. The `ramboot` command-line selector fails closed because `rd=md0` is not wired to a root device in this XNU tree, so a standalone RAM boot image is not yet buildable or verified.

**RU:** В README родительского порта заявлена загрузка до SpringBoard с тачскрином FT8756, графикой SweetMetal2 + Turnip, USB Ethernet и Sileo; это унаследованные сведения, а не результат этой ветки, полученный или повторно проверенный на устройстве. Аппаратные результаты порта iPadOS 18 не относятся к этому дереву iOS 16. В этом checkout есть backend UFS-root для существующего раздела `userdata` и экспериментальные патчи модема/WCN3990; драйверы AW8624, PM6150 QG/charger, WLED/torch и ADSP/TAS2562 из порта iPadOS 18 ещё не перенесены. Команда `ramboot` завершается с ошибкой до формирования boot line: `rd=md0` пока не подключён к root-устройству в XNU, поэтому автономный RAM-образ ещё нельзя собрать или проверить.

### Hardware map / Карта железа

| Device                                                     | State in this iOS 16 tree                                                                    |
| ---------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| FT8756 touch / тач FT8756                                  | Existing XNU patch 0098; firmware is local in `fw/`.                                         |
| Adreno 618 / графика                                       | Existing SweetMetal2 + Turnip path; do not replace with the iPadOS 18 graphics stack.        |
| UFS root / UFS-root                                        | Existing SWEET block backend; defaults to GPT `userdata` (or explicitly `ufsroot=userdata`). |
| WCN3990 + QRTR WLAN / Wi-Fi                                | Experimental patches 0099–0104, not a verified iOS 16 Wi-Fi result.                          |
| AW8624, PM6150 QG/charge, PM6150L WLED/torch, ADSP/TAS2562 | Not yet ported to XNU 8796 in this repository.                                               |

---

## Quick Reference & Workflow / Краткая инструкция

### Local inputs / Локальные файлы

**EN:** After placing the IPSW at `ipsw/iPhone10,3,iPhone10,6_16.7.16_20H392_Restore.ipsw` and the Android backup at the path in `tools/prepare-local.py`, run:

```sh
python3 tools/prepare-local.py
```

The script extracts `d22ap.adt`, the OS/Cryptex DMGs, FT8756/AW8624/Adreno firmware and modem ADSP/WLAN files. It verifies IPSW entries against their SHA-384 BuildManifest digests, and generates locally administered unicast MAC addresses instead of copying private persist data. `fw/`, `ipsw/`, and `out/` are ignored by Git. The script needs `lzfse` for Apple DeviceTree decoding (set `LZFSE=/path/to/lzfse` if it is not in `PATH`; it also checks the session's `/tmp/opencode/lzfse-src/build/bin/lzfse` fallback). This helper has workstation-oriented defaults; use `--ipsw` and `--backup` on other machines.

**RU:** После размещения IPSW по пути `ipsw/iPhone10,3,iPhone10,6_16.7.16_20H392_Restore.ipsw` и Android-бэкапа по пути из `tools/prepare-local.py` выполните:

```sh
python3 tools/prepare-local.py
```

Скрипт извлечёт `d22ap.adt`, DMG системы/Cryptex, прошивки FT8756/AW8624/Adreno и файлы ADSP/WLAN из modem. Записи IPSW проверяются по SHA-384 digest из BuildManifest; вместо копирования приватных данных persist генерируются локальные unicast MAC-адреса. `fw/`, `ipsw/`, `out/` игнорируются Git. Для распаковки DeviceTree нужен `lzfse` в `PATH`, переменная `LZFSE=/путь/к/lzfse` или резервный путь сессии `/tmp/opencode/lzfse-src/build/bin/lzfse`. Путь IPSW и бэкапа можно переопределить параметрами `--ipsw` и `--backup`.

### Persistent UFS / Постоянная установка UFS

**EN:** The documented root device remains the existing GPT `userdata` partition. On the local backup it is `/dev/block/sda18`; verify the live mapping before writing. Preserve Android and all bootloader/recovery/modem/calibration partitions. Only write `userdata` after independently verifying the partition mapping and image size. The root image builder requires macOS (`hdiutil`, `newfs_hfs`, and `diskutil`). After building both images and embedding the UFS command line (`tools/cmdline.sh ufs`, `rd=ufsroot0 ufsroot=userdata`), use the guarded helper:

```sh
tools/device.sh flash-root out/ios16-root.img
tools/device.sh boot out/shim-boot.img
```

`flash-root` asks for explicit `ERASE` confirmation and only flashes `userdata`; it erases Android user data. Never run it without confirming the live `userdata` mapping and image size.

**RU:** Задокументированное root-устройство остаётся существующим GPT-разделом `userdata`. В локальном бэкапе это `/dev/block/sda18`; перед записью проверьте актуальное соответствие устройства. Сохраните Android и все разделы загрузчика/recovery/modem/calibration. Записывайте только `userdata`, предварительно сверив раздел и размер образа. Сборщик root-образа требует macOS (`hdiutil`, `newfs_hfs`, `diskutil`). После сборки обоих образов и включения параметров UFS (`tools/cmdline.sh ufs`, `rd=ufsroot0 ufsroot=userdata`) используйте защищённый helper:

```sh
tools/device.sh flash-root out/ios16-root.img
tools/device.sh boot out/shim-boot.img
```

`flash-root` запросит явное подтверждение `ERASE` и запишет только в `userdata`; данные Android будут удалены. Не запускайте команду без проверки текущего соответствия `userdata` и размера образа.

### RAM-only / Только RAM

**EN:** `tools/cmdline.sh ramboot` fails closed and emits no boot line because this checkout has no wired `md0` HFS root backend. Consequently **there is no safe `fastboot boot` command or built `out/ios16-ramroot.img` / `out/shim-ramboot.img` yet**. Do not try the profile as a workaround; finish and validate the RAM-backed HFS root before booting. This prevents accidental access to an unverified partition and misleading boot claims.

**RU:** `tools/cmdline.sh ramboot` завершается с ошибкой и не выводит boot line, потому что в этом checkout нет подключённого `md0` HFS root backend. Поэтому **готовой безопасной команды `fastboot boot` и собранных `out/ios16-ramroot.img` / `out/shim-ramboot.img` пока нет**. Не используйте профиль как обходной путь: сначала нужно реализовать и проверить RAM-backed HFS root. Это предотвращает случайный доступ к неподтверждённому разделу и ложное заявление о загрузке.

### Submit a port card / Карточка для публикации порта

**EN — filled draft (not submitted):**

| Field                        | Entry                                                                                                                                                     |
| ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Device                       | Xiaomi Redmi Note 9 Pro (`joyeuse`, SM7125 / Snapdragon 720G)                                                                                             |
| OS / kernel                  | iOS 16.7.16 (`20H392`), XNU 8796.141.3                                                                                                                    |
| Port status                  | Experimental; this branch has no newly verified real-device boot result.                                                                                  |
| Previously reported upstream | SpringBoard, FT8756 touch, SweetMetal2 + Turnip, USB Ethernet and Sileo; inherited reports only, not re-tested here.                                      |
| Present in this tree         | SWEET UFS root backend targeting existing GPT `userdata`; experimental WCN3990/modem patches.                                                             |
| Missing / unverified         | RAM-backed HFS root; verified WLAN; AW8624, PM6150 QG/charger, WLED/torch, ADSP/TAS2562 and other hardware bring-up.                                      |
| Safe boot path               | No new device command is claimed. UFS requires a built image and verified `userdata` mapping; flashing erases Android user data. RAM boot is unavailable. |
| Source                       | [project-liftium-ios-joyeuse](https://github.com/VasechkaVR/project-liftium-ios-joyeuse); upstream credits in this README.                                |

**RU — заполненный черновик (не отправлен):**

| Поле                     | Значение                                                                                                                                                                   |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Устройство               | Xiaomi Redmi Note 9 Pro (`joyeuse`, SM7125 / Snapdragon 720G)                                                                                                              |
| ОС / ядро                | iOS 16.7.16 (`20H392`), XNU 8796.141.3                                                                                                                                     |
| Статус порта             | Экспериментальный; эта ветка не содержит нового подтверждённого результата загрузки на устройстве.                                                                         |
| Ранее заявлено апстримом | SpringBoard, тач FT8756, SweetMetal2 + Turnip, USB Ethernet и Sileo; это унаследованные сведения, здесь они не перепроверялись.                                            |
| Есть в этом дереве       | Backend SWEET UFS для существующего GPT-раздела `userdata`; экспериментальные патчи WCN3990/modem.                                                                         |
| Не готово / не проверено | RAM-backed HFS root; подтверждённый WLAN; AW8624, PM6150 QG/charger, WLED/torch, ADSP/TAS2562 и дальнейшая аппаратная поддержка.                                           |
| Безопасная загрузка      | Новая команда для устройства не заявляется. Для UFS нужны собранный образ и проверенное соответствие `userdata`; прошивка удаляет данные Android. RAM-загрузка недоступна. |
| Исходный код             | [project-liftium-ios-joyeuse](https://github.com/VasechkaVR/project-liftium-ios-joyeuse); кредиты апстрима указаны выше.                                                   |

---

_Upstream credits retained / Кредиты апстрима сохранены: [maxexcloo/ios-joyeuse](https://github.com/maxexcloo/ios-joyeuse), [olaffx/ios-miatoll](https://github.com/olaffx/ios-miatoll), [dipa-studio/ios-sweet](https://github.com/dipa-studio/ios-sweet), [MakrSas/ios-topaz](https://github.com/MakrSas/ios-topaz), and the **HackiOS** team / команда **HackiOS**. XNU source remains under APSL 2.0; see `LICENSE` for repository licensing._
