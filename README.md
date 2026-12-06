# PulseClick RU

**Версия 2.1** · Современный интерфейс Aurora, улучшенный поиск изображений и оптимизированные мини‑виджеты.

<p align="center">
  <img src="assets/pulseclick.png" alt="PulseClick" width="128">
</p>

<p align="center"><b>Кликай. Автоматически.</b></p>

PulseClick — оконный авто-кликер для Windows с визуальным редактором сценариев, автоматическим нажатием клавиш, поиском изображений на экране и настраиваемыми мини-виджетами.

## Возможности

- **Сценарии кликов:** любое количество экранных точек, выбор кнопки мыши, интервалы, циклы и клики по текущей позиции курсора.
- **Клавиши и сочетания:** запись нескольких клавиш, одновременные сочетания или последовательное воспроизведение, удержание, паузы и повторения.
- **Поиск по изображению:** до пяти фрагментов экрана, распознавание увеличенных и уменьшенных объектов, подтверждение совпадения и точный клик по видимой области.
- **Авто-бой:** поиск маркеров боя, автоматическое нажатие боевой кнопки и продолжение исследования после завершения боя.
- **Интерфейс Aurora:** современная навигация по пяти разделам, русский и английский языки, а также возможность вернуться к классическому виду.
- **Мини-виджеты:** 10 визуальных стилей, варианты рамок, цвета и анимации; боковая панель или радиальное меню по нажатию.
- **Полный доступ из мини-меню:** компактные панели точек, клавиш, курсора и поиска изображений без открытия главного окна.
- **Быстрая отрисовка:** кеширование изображений и поэтапная подготовка кадров анимации без блокировки переключения вкладок и настроек.
- **Автосохранение:** профиль и настройки сохраняются локально в `%LOCALAPPDATA%\PulseClick\profile.json`.

## Горячие клавиши по умолчанию

| Клавиша | Действие |
| --- | --- |
| `F6` | Выбор экранных точек |
| `F8` | Запуск или остановка сценария |
| `Esc` | Аварийная остановка сценария или отмена выбора точек |

Горячие клавиши можно изменить в настройках. При выборе точек левая кнопка мыши добавляет точку, правая — сохраняет набор.

## Требования

- Windows 10 или Windows 11, 64-разрядная версия.
- Для запуска готовой сборки Python не требуется.
- Для запуска из исходного кода рекомендуется Python 3.12.

## Установка и запуск из исходного кода

Выполните команды в корне проекта:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python app.py
```

## Готовая сборка

После сборки исполняемый файл находится в `dist\PulseClick.exe`. Это автономная однофайловая версия: Python и зависимости на компьютере пользователя не нужны.

Для повторной сборки:

```powershell
.venv\Scripts\python -m PyInstaller --noconfirm PulseClick.spec
```

Иконка и необходимые изображения уже перечислены в `PulseClick.spec`. Чтобы заново создать ICO из `assets\pulseclick.png`:

```powershell
.venv\Scripts\python scripts\create_icon.py
```

## Проверка

Запуск автоматических тестов:

```powershell
.venv\Scripts\python -m unittest discover -s tests -v
```

Проверка главного окна, мини-виджета, радиального меню и компактных панелей в собранном EXE:

```powershell
.venv\Scripts\python scripts\smoke_exe.py
```

## Структура проекта

```text
app.py                  Точка входа
pulseclick/             Интерфейс, сценарии, ввод и мини-виджеты
assets/                 Иконки и изображения приложения
scripts/                Сборка ресурсов и проверки
tests/                  Автоматические тесты
PulseClick.spec         Конфигурация PyInstaller
pulseclick.manifest     Манифест Windows
requirements.txt        Зафиксированные зависимости
```

## Безопасное использование

Автоматический ввод может быть ограничен правилами отдельных программ и игр. Используйте PulseClick только там, где такая автоматизация разрешена. `Esc` и `F8` по умолчанию останавливают выполнение сценария.

# PulseClick ENG

**Version 2.1** · Modern Aurora interface, improved image recognition, and optimized mini-widgets.

<p align="center">
  <img src="assets/pulseclick.png" alt="PulseClick" width="128">
</p>

<p align="center"><b>Click. Automatically.</b></p>

PulseClick is a window-based auto-clicker for Windows with a visual script editor, automatic key presses, on-screen image search, and customizable mini-widgets.

## Features

- **Click scenarios:** any number of on‑screen points, mouse button selection, intervals, cycles, and clicks at the current cursor position.
- **Keys and shortcuts:** recording multiple keys, simultaneous shortcuts or sequential playback, hold, pause, and repeat.
- **Image search:** up to five screen fragments, enlarged and reduced object recognition, match confirmation, and precise clicks on the visible area.
- **Auto-battle:** battle-marker detection, automatic battle-button clicks, and exploration resuming after combat.
- **Aurora interface:** modern navigation across five sections, Russian and English languages, and an optional classic layout.
- **Mini‑widgets:** 10 visual styles, frame variants, colors, and animations; a sidebar or a radial menu that appears on tap.
- **Full access from the mini-menu:** compact panels for points, keys, cursor, and image search without opening the main window.
- **Responsive rendering:** image caching and incremental animation-frame preparation keep tabs and settings responsive.
- **Auto-save:** the profile and settings are saved locally in `%LOCALAPPDATA%\PulseClick\profile.json`.

## Default hotkeys

| Key | Action |
| --- | --- |
| `F6` | Select screen points |
| `F8` | Start or stop the script |
| `Esc` | Emergency stop the script or cancel point selection |

Hotkeys can be changed in the settings. When selecting points, the left mouse button adds a point, and the right button saves the set.

## Requirements

- Windows 10 or Windows 11, 64-bit version.
- No Python is required to run the ready-made build.
- Python 3.12 is recommended to run from source code.

## Installation and running from source code

Run the following commands in the project root:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python app.py
```

## Ready-made build

After the build, the executable file is located in `dist\PulseClick.exe`. This is a standalone single-file version: Python and dependencies are not required on the user’s computer.

To rebuild:

```powershell
.venv\Scripts\python -m PyInstaller --noconfirm PulseClick.spec
```

The icon and required images are already listed in `PulseClick.spec`. To recreate the ICO from `assets\pulseclick.png`:

```powershell
.venv\Scripts\python scripts\create_icon.py
```

## Check

Running automated tests:

```powershell
.venv\Scripts\python -m unittest discover -s tests -v
```

Checking the main window, mini-widget, radial menu, and compact panels in the built EXE:

```powershell
.venv\Scripts\python scripts\smoke_exe.py
```

## Project Structure

```text
app.py                  Entry point
pulseclick/             Interface, scripts, input, and mini-widgets
assets/                 Application icons and images
scripts/                Resource assembly and checks
tests/                  Automated tests
PulseClick.spec         PyInstaller configuration
pulseclick.manifest     Windows manifest
requirements.txt         Fixed dependencies
```

## Safe Use

Automatic input may be restricted by the rules of individual programs and games. Use PulseClick only where such automation is permitted. `Esc` and `F8` stop the script execution by default.
