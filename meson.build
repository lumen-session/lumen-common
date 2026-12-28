project('lumen-common', version: '3.7', license: 'GPL-2.0-or-later', meson_version: '>= 0.62')

# Every part of Lumen installs into the same places: programs in bindir,
# Python modules in share/lumen-wm. That is the contract between repositories.
prefix = get_option('prefix')
bindir = prefix / get_option('bindir')
datadir = get_option('datadir')
pkgdatadir = datadir / 'lumen-wm'

conf = configuration_data()
conf.set('domain', meson.project_name())
conf.set('localedir', prefix / get_option('localedir'))
conf.set('themedir', prefix / datadir / 'themes')
conf.set('pkgdatadir', prefix / pkgdatadir)
conf.set('bindir', bindir)
conf.set('sysconfdir', prefix / get_option('sysconfdir'))

install_data('src/lumen-autostart', install_dir: get_option('bindir'), install_mode: 'rwxr-xr-x')
install_data('src/lumen-keep', install_dir: get_option('bindir'), install_mode: 'rwxr-xr-x')
install_data('src/lumen-claude-usage', install_dir: get_option('bindir'), install_mode: 'rwxr-xr-x')

foreach m : ['lumen_theme', 'lumen_store', 'lumen_system', 'lumen_session', 'lumen_session_x11', 'lumen_session_wayland',
             'lumen_wl', 'lumen_busy', 'lumen_transition', 'lumen_water', 'lumen_wallpapers',
             'lumen_autostart', 'lumen_config', 'lumen_distro', 'lumen_textio']
  configure_file(input: 'src' / m + '.py.in', output: m + '.py',
                 configuration: conf, install_dir: pkgdatadir)
endforeach
