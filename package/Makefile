include /env.mak

# 'build/docker-entrypoint.sh' puts the verified installer into this directory.
IPP_PKGNAME := ipp.deb
IPP_DPKG_DIR := ipppkg
IPP_INSTALL_DIR := build

all: $(IPP_INSTALL_DIR)

$(IPP_INSTALL_DIR): $(IPP_PKGNAME)
	mkdir -p $(IPP_INSTALL_DIR)/bin $(IPP_INSTALL_DIR)/lib
	dpkg -x $(IPP_PKGNAME) $(IPP_DPKG_DIR)
# The installer of IPP is the program itself. It runs from its own folder under the name 'light'.
	cp $(IPP_DPKG_DIR)/var/lib/etn-ipp-linux/bootstrap/*.run $(IPP_INSTALL_DIR)/light
	chmod +x $(IPP_INSTALL_DIR)/light
# The LGPL of libusb asks for a copy of its text with the library.
	cp -L libusb/libusb/.libs/libusb-1.0.so.0 $(IPP_INSTALL_DIR)/lib
	cp libusb/COPYING $(IPP_INSTALL_DIR)/lib
# IPP calls the script at this path of its own folder.
	cp bin/action.sh $(IPP_INSTALL_DIR)/bin
# Copy IPP NUT proxy.
	cp src/build/ipp_nut_proxy $(IPP_INSTALL_DIR)/ipp_nut_proxy
	chmod 0750 $(IPP_INSTALL_DIR)/ipp_nut_proxy
	cp ipp_web.py $(IPP_INSTALL_DIR)

install: $(IPP_INSTALL_DIR)
	cp -a $(IPP_INSTALL_DIR)/* $(DESTDIR)

clean:
	rm -rf $(IPP_DPKG_DIR) $(IPP_INSTALL_DIR)
