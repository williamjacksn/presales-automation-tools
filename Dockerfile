FROM oraclelinux:8.3

COPY requirements.txt /presales-automation-tools/requirements.txt

RUN /usr/bin/yum --assumeyes update \
 && /usr/bin/yum --assumeyes install gcc libpq libpq-devel python38 python38-devel https://download.oracle.com/otn_software/linux/instantclient/19800/oracle-instantclient19.8-basic-19.8.0.0.0-1.x86_64.rpm \
 && /usr/bin/python3 -m ensurepip \
 && /usr/bin/python3 -m pip install --upgrade --no-cache-dir pip setuptools wheel \
 && /usr/bin/python3 -m pip install --no-cache-dir --requirement /presales-automation-tools/requirements.txt \
 && /usr/bin/yum --assumeyes remove gcc libpq-devel python38-devel \
 && /usr/bin/yum --assumeyes autoremove \
 && /usr/bin/yum --verbose clean all

RUN /usr/bin/ln --symbolic /lib64/libnsl.so.2 /lib64/libnsl.so.1

ENV APP_VERSION="2021.0" \
    LD_LIBRARY_PATH="/lib64:/usr/lib/oracle/19.8/client64/lib" \
    PYTHONUNBUFFERED="1" \
    TZ="Etc/UTC"

ENTRYPOINT ["/usr/bin/python3"]
