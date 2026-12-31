include /env.mak

# 'build/docker-entrypoint.sh' puts the verified installer into this directory.
IPP_PKGNAME := ipp.deb
IPP_DPKG_DIR := ipppkg
IPP_INSTALL_DIR := build

all: $(IPP_INSTALL_DIR) build

$(IPP_INSTALL_DIR): $(IPP_PKGNAME)
	dpkg -x $(IPP_PKGNAME) $(IPP_DPKG_DIR)
	./$(IPP_DPKG_DIR)/usr/local/eaton/IntelligentPowerProtector/mc2-install -install -silent -dir $(PWD)/$(IPP_INSTALL_DIR)
	chmod +x $(IPP_INSTALL_DIR)/mc2
# Remove unused desktop files.
	rm -r $(IPP_INSTALL_DIR)/desktop
# Remove webpanel certificate and private key. We generate a new unique pair in 'postinst'.
	rm $(IPP_INSTALL_DIR)/bin/key.pem $(IPP_INSTALL_DIR)/bin/cert.pem
# 'postinst' writes the low battery signal script into this folder.
	mkdir -p $(IPP_INSTALL_DIR)/configs/actions
# Copy IPP NUT proxy.
	cp src/build/ipp_nut_proxy $(IPP_INSTALL_DIR)/ipp_nut_proxy
	chmod 0750 $(IPP_INSTALL_DIR)/ipp_nut_proxy

install: $(IPP_INSTALL_DIR)
	cp -a $(IPP_INSTALL_DIR)/* $(DESTDIR)

clean:
	rm -rf $(IPP_DPKG_DIR) $(IPP_INSTALL_DIR)
