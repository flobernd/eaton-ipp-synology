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

![Eaton IPP](./images/ipp.png)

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
- Seamless integration with Eaton Intelligent Power Manager (IPM)

With this solution, you can apply consistent shutdown conditions across both IPP agents and IPM-managed servers. For example, you can
ensure the NAS is only powered down after dependent systems, such as servers or clusters, have been safely shut down.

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

The build also downloads Eaton's installer and checks its SHA-256. When the download fails, open the URL from the error
message in a browser, save the file as `build/downloads/ipp-linux_1.75.183-1_amd64.deb` and run `./build.sh` again.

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

The package is for x86_64 models.

The package works with a UPS that has a network card. It cannot use a UPS that is connected by USB, because DSM gives a
package no write access to USB devices. For such a UPS, you do not need the package. Select the UPS type for USB in the
UPS settings of DSM instead.

The package contains a NUT proxy, which passes the shutdown signal of IPP to the UPS monitoring of DSM. The proxy needs
the TCP port 3493 free and accepts connections from the NAS itself alone.

IPP 1.75 has the vulnerabilities CVE-2026-22615 to CVE-2026-22619, which affect each version below 2.0.

## Install the Package

Open the "Package Center" and select "Manual Install." Choose the `eaton-ipp-x86_64-*.spk` package file and complete the wizard to install
it.

Check the "Run after installation" option if you want the package to start automatically after installation.

If you want to manually start or stop the package later, you can do so from the DSM Package Center.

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

To begin the configuration, open the IPP web interface at `https://<address of the NAS>:4680`. The default login
credentials are `admin` for both username and password.

After logging in, navigate to the "Auto Discovery" menu to detect and connect to your UPS. Once connected, go to the "Shutdown" menu to
configure the detected power source and specify the corresponding outlet/group.

For more detailed information about configuration options and advanced settings, refer to the
[official Eaton IPP User Guide (PDF)](https://www.eaton.com/content/dam/eaton/products/backup-power-ups-surge-it-power-distribution/power-management-software-connectivity/eaton-intelligent-power-protector/eaton-ipp-user-guide-p-164000291.pdf).

**Important:** In the "Shutdown" > "Configuration" section, ensure that you retain the default settings for both "Shutdown Type" and
"Shutdown Script". Any other value **will not work**!

The default values are:

- "Shutdown Type": `Script`
- "Shutdown Script": `/usr/local/packages/@appstore/eaton-ipp/configs/actions/signal_lb.sh`

> [!WARNING]
> Changing these options will prevent the shutdown functionality from working properly.

> [!NOTE]
> If the configuration is incorrect, the package will display a warning at startup.

### Test the Shutdown Command

It is highly recommended to verify the shutdown behavior by using the "Test shutdown" option found in the "Shutdown" section of the IPP
web-interface.

If everything is functioning correctly, DSM enters safe mode. At the shutdown signal, DSM stops each package, IPP and
the proxy among them, and SSH within about 5 seconds, and it mounts the root file system read-only within about 10
seconds. The NAS stays in safe mode until its power is cut, and it starts again when power returns. To end the test, cut
the power of the NAS and restore it.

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
