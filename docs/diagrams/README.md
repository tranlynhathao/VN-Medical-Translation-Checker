# Diagrams

`overview.drawio` is the editable source (draw.io); `overview.svg` is the export used by the README. It has its own white background, so it reads in light and dark themes.

```bash
drawio -x -f svg --embed-svg-images --svg-theme light -b 0 -o overview.svg overview.drawio
drawio -x -f png -s 2 -o overview.png overview.drawio  # only to look at it
```

Icons: [Lucide](https://lucide.dev) 0.460.0, ISC licence.
