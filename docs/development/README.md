# Разработка

Общие инструменты и материалы для подготовки новых руководств:

- [Инструменты Windows, macOS и Linux](host-tools.md).
- [Windows-автоматизация: интерфейсы и проверки](windows-automation.md).
- [Камерные работы AR0234 и IMX296](cameras.md).

Готовое решение переносится в `docs/guides` после проверки команд на SBC.
Руководство должно содержать цель, применимую конфигурацию, версии входных
файлов, последовательность действий и признаки успешного результата.
Аппаратная проверка фиксируется отдельно от CI и сборки.

The [Android storage guide](../guides/android-data-capacity.md) records the verified
`/data` capacity on the tested Toshiba UFS. See the [camera notes](cameras.md)
for board observations and the camera packages for device-specific work.

## Qualification issues

- Host and recovery checks · [#7](https://github.com/pOmelchenko/radxa_dragon_q6a/issues/7) · [#8](https://github.com/pOmelchenko/radxa_dragon_q6a/issues/8)
- Firmware inventory · [#9](https://github.com/pOmelchenko/radxa_dragon_q6a/issues/9)
- Ethernet baseline · [#10](https://github.com/pOmelchenko/radxa_dragon_q6a/issues/10)
- [J10 touch wake](../../tools/target/linux/j10-wake/README.md) · [#12](https://github.com/pOmelchenko/radxa_dragon_q6a/issues/12)

Check the linked issues for scope, prerequisites and current decisions.
Only the documented test configuration carries a hardware result.
