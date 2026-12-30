# Eaton® Intelligent Power® Protector for Synology® DSM 7

[![MIT License][license-shield]][license-url]
[![Contributors][contributors-shield]][contributors-url]
[![Forks][forks-shield]][forks-url]
[![Stargazers][stars-shield]][stars-url]
[![Issues][issues-shield]][issues-url]

<!-- markdownlint-disable MD033 -->

<br />

<div align="center">
  <a href="https://github.com/flobernd/eaton-ipp-synology">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="images/eaton-logo-dark.png" width="auto" height="80px">
      <source media="(prefers-color-scheme: light)" srcset="images/eaton-logo.png" width="auto" height="80px">
      <img alt="Logo" src="images/eaton-logo.png" width="auto" height="80px">
    </picture>
  </a>
  <h3 align="center">Eaton® Intelligent Power® Protector for Synology® DSM</h3>
  <p align="center">
    Build Eaton® Intelligent Power® Protector for Synology® DiskStation Manager (DSM) 7
    <br />
    <a href="https://www.eaton.com/us/en-us/catalog/backup-power-ups-surge-it-power-distribution/eaton-intelligent-power-protector.html">
      <strong>Explore the official Eaton® IPP documentation</strong>
    </a>
    <br />
    <br />
  </p>
</div>

<!-- markdownlint-enable MD033 -->

## About the Project

Eaton's Intelligent Power Protector (IPP) software provides graceful, automatic shutdown of network devices during a prolonged power
disruption, preventing data loss and saving work-in-progress.

Eaton IPP is distributed on the offical
[download page](https://www.eaton.com/us/en-us/forms/backup-power-ups-surge-it-distribution/eaton-intelligent-power-protector-software-download-form.html)
for multiple platforms, however - as of today - Eaton does not provide a native DSM package.

Although DSM 7 provides integrated functionality for generic UPS monitoring via NUT, it lacks the necessary configuration options to
precisely control the shutdown time of the NAS in the overall shutdown sequence.

Eaton IPP for DSM connects your protected Synology NAS directly to the UPS Network Management Card, enabling centralized management of the
shutdown sequence. Key benefits include:

- Fine-grained control over the timing of shutdown events
- Flexible configuration of shutdown order and delays across multiple agents
- Assignment of specific power sources or output groups (main, outlet 1, outlet 2)

With this solution, you can apply consistent shutdown conditions across your IPP agents. For example, you can ensure the
NAS is only powered down after dependent systems, such as servers or clusters, have been safely shut down.

This repository contains tooling to build and package Eaton IPP for Synology DSM 7 using the official Eaton IPP deb installer package.

## Build the Package

The build needs an x86_64 Linux host with Docker. Clone the repository and run the build script:

```bash
git clone https://github.com/flobernd/eaton-ipp-synology
cd eaton-ipp-synology/build
./build.sh
```

The first run downloads the Synology Toolkit and takes some time. The finished package is in the `build/packages` folder
of the repository.

The build also downloads Eaton's installer and the source of libusb and checks the SHA-256 of each file. When a download
fails, open the URL from the error message in a browser, save the file in `build/downloads` as
`eaton-ipp-linux-2-00-1019.deb` or `libusb-1.0.30.tar.bz2`, and run `./build.sh` again.

The script keeps the Docker image and one container for each checkout of the repository, which speeds up later builds.
Two options replace them:

- `--force-build` builds the image again and creates a new container.
- `--force-recreate` creates a new container from the existing image.

> [!NOTE]
> When you no longer need them, remove the containers of each checkout and the images of each toolkit version:
>
> ```bash
> docker rm -f $(docker ps -aq --filter name=eaton-ipp-synology-builder-)
> docker rmi $(docker images -q eaton-ipp-synology-builder)
> ```

## Limits

The package is for x86_64 models with DSM 7.2 or later.

The package needs a UPS with a network card that IPP 2.0 can talk to. IPP 2.0 reaches the card over MQTT (TCP port 8883
of the card), which Eaton documents for its gigabit network cards Network-M2 and Network-M3. The package was not tested
with an older card such as the Network-MS, and IPP 2.0 offers no SNMP for it. For such a card, use the package with
IPP 1.75 on the branch [`1.75`](https://github.com/flobernd/eaton-ipp-synology/tree/1.75).

The package cannot use a UPS that is connected by USB, because each USB device belongs to root on DSM and the user
account of the package has no right to write to it. For such a UPS, you do not need the package. Select the UPS type for
USB in the UPS settings of DSM instead.

The package contains a NUT proxy, which passes the shutdown signal of IPP to the UPS monitoring of DSM. The proxy needs
the TCP port 3493 free and accepts connections from the NAS itself alone. The package also needs the TCP port 4680 free,
and the TCP port 4679 on the loopback address.

Your browser needs to reach the port 4680 of the NAS itself, so the page of IPP does not open through QuickConnect or a
reverse proxy.

Each process on the NAS can reach IPP on `127.0.0.1:4679` with no login.

IPP 2.0 does not start without libusb. The package therefore contains libusb 1.0.30 under the LGPL-2.1, built from the
source that the build downloads.

## Install the Package

Open the "Package Center" and select "Manual Install." Choose the `eaton-ipp-x86_64-*.spk` package file and complete the wizard to install
it.

Check the "Run after installation" option if you want the package to start automatically after installation.

If you want to manually start or stop the package later, you can do so from the DSM Package Center.

## Upgrade from IPP 1.75

IPP 2.0 does not take the settings of IPP 1.75 over. After the upgrade, set up the UPS again as described in
[Configure IPP](#configure-ipp). The NAS is not protected until then.

## Configure UPS Monitoring in DSM

To enable native UPS monitoring functionality in Synology DSM and to configure it to monitor the Eaton IPP proxy UPS, follow these steps:

1. Navigate to **Control Panel** > **Hardware & Power** > **UPS**.
2. Ensure that **Enable UPS support** is checked.
3. Set the **UPS type** to **Synology UPS Server**.
4. For **Network UPS server IP**, enter the IP address of your NAS (any network interface will work).
5. Go to **Control Panel** > **Hardware & Power** > **General** and make sure that **Restart automatically when power supply issue is fixed**
   is checked.

> [!WARNING]
> Without the "Restart automatically when the power supply is restored" option, DSM will shut down correctly but will not boot back up when
> the UPS cycles its outlets. You would have to press the physical power button on the NAS to bring it back online.

To verify the setup, click the **Device Information** button in the DSM UPS settings. This should display some static data, such as:

- **Model:** Eaton Intelligent Power Protector Relay

If you see this information, the Eaton IPP proxy UPS integration is working as expected.

> [!IMPORTANT]
> It is important to configure a static IP address for your NAS. If the NAS uses a dynamic IP (via DHCP), it may lose connection to the
> UPS proxy server, resulting in unreliable UPS monitoring and shutdown functionality.

<details>
  <summary>Additional context</summary>

  Synology DSM uses [NUT (Network UPS Tools)](https://networkupstools.org/) under the hood for its native UPS monitoring.

  The Eaton IPP NUT proxy server runs locally on the NAS, which would suggest that `127.0.0.1` (the loopback address)
  could be used as the Network UPS server IP. Unfortunately, Synology's configuration UI enforces strict validation and
  does not allow entering the loopback IP, so this is not possible - even though it would be the most straightforward solution.

</details>

## Configure IPP

Sign in to DSM as an administrator and open IPP from the main menu of DSM. IPP has no login of its own.

At the first visit, your browser warns about the certificate, because the package creates the certificate itself. The
link from DSM works for one minute. When the page asks you to open IPP from the main menu of DSM, do so again.

A fresh install protects nothing. Add the network card of your UPS as the power source in the page of IPP.

> [!WARNING]
> Keep the shutdown type at a value other than `none`. With `none`, IPP does not shut the NAS down, and the UPS still
> cuts the power.

The package shows a warning on the DSM desktop at each start while no power source is set or the shutdown type is
`none`.

"Shutdown duration" is the time from the shutdown signal until the UPS cuts the power. The package sets it to 120
seconds. Raise the value when the NAS needs longer to stop its services.

## Disclaimer

When battery power is low, the native DSM UPS integration will place the NAS into safe mode rather than fully shutting it down.

Synology has made a - in my opinion - questionable design decision by implementing an automatic reboot mechanism: if the main power
returns before the UPS is exhausted or its shutdown sequence is completed (i.e., while the NAS is still powered by the UPS), DSM will
automatically exit safe mode and restart the system.

While this behavior makes sense in simple scenarios where the UPS is directly attached to the NAS and no other devices are connected
(or all other devices have a similar recovery functionality), it does not make sense in advanced setups involving network UPS powering
multiple devices. In this case, the UPS is most of the times configured to keep the shutdown sequence running until the end - even when
power returns - in order to power cycle all devices (forced reboot).

If DSM initiates its own reboot before the UPS has completed its shutdown sequence, the NAS becomes susceptible to an improper shutdown
when power is lost again. This behavior ultimately defeats the purpose of the UPS and undermines the protection it is designed to provide.

With the Eaton IPP UPS proxy, the standard automatic reboot behavior of DSM does not work. DSM stops the proxy on
the way into safe mode, so nothing tells DSM that the power is back. The UPS therefore has to cut the power of the NAS
once: **configure the UPS to briefly cut the power and reboot itself after power is restored (forced reboot)**.

## IPP 1.75

The branch [`1.75`](https://github.com/flobernd/eaton-ipp-synology/tree/1.75) of this repository holds the package with
IPP 1.75. Use it for a NAS with DSM 7.0 or 7.1. Use it as well for a UPS with an older network card such as the
Network-MS, on DSM 7.0 or later.

IPP 1.75 has the vulnerabilities CVE-2026-22615 to CVE-2026-22619, which affect each version below 2.0.

## License

Docker Eaton Intelligent Power Protector for Synology DSM is licensed under the MIT license.

Eaton® Intelligent Power® Protector is licensed under its respective license.

[contributors-shield]: https://img.shields.io/github/contributors/flobernd/eaton-ipp-synology.svg?style=flat-square
[contributors-url]: https://github.com/flobernd/eaton-ipp-synology/graphs/contributors
[forks-shield]: https://img.shields.io/github/forks/flobernd/eaton-ipp-synology.svg?style=flat-square
[forks-url]: https://github.com/flobernd/eaton-ipp-synology/network/members
[stars-shield]: https://img.shields.io/github/stars/flobernd/eaton-ipp-synology.svg?style=flat-square
[stars-url]: https://github.com/flobernd/eaton-ipp-synology/stargazers
[issues-shield]: https://img.shields.io/github/issues/flobernd/eaton-ipp-synology.svg?style=flat-square
[issues-url]: https://github.com/flobernd/eaton-ipp-synology/issues
[license-shield]: https://img.shields.io/github/license/flobernd/eaton-ipp-synology.svg?style=flat-square
[license-url]: https://github.com/flobernd/eaton-ipp-synology/blob/master/LICENSE
