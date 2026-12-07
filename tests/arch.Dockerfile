FROM docker.io/library/archlinux:base-devel
RUN pacman -Syu --noconfirm --needed archlinux-keyring \
    && pacman -S --noconfirm --needed curl desktop-file-utils git gnupg namcap \
        python-pytest weston xdotool xorg-server-xvfb xorg-xdpyinfo \
    && pacman -Scc --noconfirm
RUN useradd --create-home builder \
    && printf 'builder ALL=(root) NOPASSWD: /usr/bin/pacman\n' > /etc/sudoers.d/builder
