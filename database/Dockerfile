FROM postgres:18-alpine AS build
RUN apk add --no-cache build-base curl \
 && curl -fsSL --retry 3 https://codeload.github.com/pgvector/pgvector/tar.gz/5ffa949c3f286ec8fe3b37ec4c17dd24d2522afc -o /tmp/vector.tar.gz \
 && tar xzf /tmp/vector.tar.gz --strip-components=1 -C /tmp \
 && make -C /tmp -j2 OPTFLAGS="" with_llvm=no \
 && make -C /tmp install DESTDIR=/out with_llvm=no
FROM postgres:18-alpine
COPY --from=build /out/ /
