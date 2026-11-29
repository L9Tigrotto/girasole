<p align="center"><img src="custom_components/girasole/brand/icon.png" width="128" alt=""></p>

# Girasole

Your solar system in plain words, as a page in Home Assistant.

*Girasole* is Italian for sunflower: the flower that turns to follow the sun. The page does the same, with what the sun is doing now and will do in the days ahead.

It says "The house is using energy from the panels" instead of showing watts, tells how long the battery will last, and gives one line of advice for the moment, like "Dishes to wash? The sun is ready!". Another line says when to start the washer. You can add [advice lines of your own](docs/setup.md#your-own-advice-lines).

- **Any brand:** it reads Home Assistant's own Energy settings.
- **Three pages:** Now, Energy and Money (payback, prices, the month balance). Swipe on a phone, side by side on a wide screen.
- **8 languages**, light and dark, 12 or 24 hour clock, following each user's profile.
- **Private:** no household or energy data leaves Home Assistant. It asks Open-Meteo for the weather and, with the PUN estimate on, GME for public prices ([Privacy](docs/setup.md#privacy)).
- **Installs** from the Marketplace as an integration, with no build step.

![Now, Energy and Money side by side on a desktop, dark theme](docs/screenshots/desktop-dark.png)

On a phone, one page at a time:

<p>
  <img src="docs/screenshots/phone-dark-now.png" width="200" alt="Now page on a phone, dark theme">
  <img src="docs/screenshots/phone-dark-energy.png" width="200" alt="Energy page on a phone, dark theme">
  <img src="docs/screenshots/phone-dark-money.png" width="200" alt="Money page on a phone, dark theme">
</p>

[All screenshots](docs/screenshots.md), light theme and the sky at dawn, midday, dusk and night included.

## Quick start

1. Settings, Marketplace, **Add from link**: add `https://github.com/L9Tigrotto/girasole` (type **Integration**), install **Girasole** and restart Home Assistant. Before 2026.11, add it in HACS as a custom repository of type **Integration**.
2. Settings, Devices & services, Add integration, **Girasole**. The page appears in the sidebar.
3. Settings, Dashboards, Energy: set the solar panels' forecast to **Girasole**, and to nothing else.

You need the Energy dashboard set up with a power sensor for the solar panels. A grid power sensor, a battery, prices and a solar forecast are optional: each turns on more of the page. Options, install by hand, a FAQ and troubleshooting are in the [setup guide](docs/setup.md).

## More

- [Setup guide](docs/setup.md): install, options, prediction levels, FAQ, troubleshooting.
- [How it works](docs/how-it-works.md): how each forecast, figure and advice line is worked out.
- [Screenshots](docs/screenshots.md): every page, light and dark, phone and desktop.
- [Development](docs/development.md): the preview tool, its checks, testing a local copy, adding a language.

Translations other than Italian were not checked by a native speaker. Corrections are welcome.

## Licence

MIT, see [LICENSE](LICENSE). Accent colours from [Catppuccin](https://github.com/catppuccin/catppuccin). Icons from [Lucide](https://lucide.dev) (ISC and MIT, notices at the end of `custom_components/girasole/frontend/girasole.js`).
