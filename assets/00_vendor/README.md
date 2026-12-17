# Dashboard dependencies

Dash serves these files locally in filename order. No theme or icon CDN is needed.

* Bootswatch Darkly 5.3.6 includes Bootstrap 5.3.6. Source [npm tarball](https://registry.npmjs.org/bootswatch/-/bootswatch-5.3.6.tgz), SHA-256 `c03da3657aaf45dacbb5461ea1d17c7522d06d0c0b835089aa07139fb2f31cda`. Extract `dist/darkly/bootstrap.min.css` and remove the Google Fonts import and source map reference. The system font stack supplies the fallback.
* Bootstrap Icons 1.11.3. Source [npm tarball](https://registry.npmjs.org/bootstrap-icons/-/bootstrap-icons-1.11.3.tgz), SHA-256 `c68c68dc483cc06c897873d2452e23d33f21865d205edc51349332313bdfdae5`. Extract the minified stylesheet and WOFF2 font. Use the local relative WOFF2 path, without query strings or the legacy WOFF format.

Keep the accompanying MIT notices when updating these files.
