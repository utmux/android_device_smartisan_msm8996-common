#include "FingerprintStorage.h"
#include <cassert>
#include <cstdlib>
#include <fstream>
#include <iostream>

int main() {
    using namespace smartisan;
    using D = DirectoryState;
    using C = StorageChoice;
    const auto p = storagePaths(10);
    assert(p.legacy == "/data/system/users/10/fpdata");
    assert(p.vendor == "/data/vendor_de/10/fpdata");
    assert(chooseStorage(p,p.legacy,D::Empty,D::Empty)==C::Vendor);
    assert(chooseStorage(p,p.legacy,D::Empty,D::NonEmpty)==C::Vendor);
    assert(chooseStorage(p,p.legacy,D::NonEmpty,D::Empty)==C::Legacy);
    assert(chooseStorage(p,p.legacy,D::NonEmpty,D::Missing)==C::Legacy);
    assert(chooseStorage(p,p.legacy,D::NonEmpty,D::NonEmpty)==C::Reject);
    assert(chooseStorage(p,p.legacy,D::Empty,D::Missing)==C::Reject);
    assert(chooseStorage(p,p.legacy,D::Invalid,D::Empty)==C::Reject);
    assert(chooseStorage(p,p.legacy,D::Empty,D::Invalid)==C::Reject);
    assert(chooseStorage(p,p.legacy,D::Missing,D::Empty)==C::Reject);
    assert(chooseStorage(p,p.vendor,D::Missing,D::Empty)==C::Vendor);
    assert(chooseStorage(p,p.vendor,D::NonEmpty,D::Empty)==C::Reject);
    assert(chooseStorage(p,storagePaths(11).legacy,D::Empty,D::Empty)==C::Reject);
    assert(chooseStorage(p,p.legacy+"/../fpdata",D::Empty,D::Empty)==C::Reject);
    assert(chooseStorage(p,p.legacy+std::string("\0hidden",7),D::Empty,D::Empty)==C::Reject);

    char tmp[]="/tmp/hf9-fpc-storage-XXXXXX";
    assert(mkdtemp(tmp));
    const std::string base(tmp), dir=base+"/fpdata", file=dir+"/user.db.bak",
        link=base+"/link", nested=base+"/nested";
    assert(mkdir(dir.c_str(),0700)==0);
    assert(inspectStorageDirectory(dir,getuid(),getgid())==D::Empty);
    assert(inspectStorageDirectory(dir,getuid()+1,getgid())==D::Invalid);
    assert(inspectStorageDirectory(base+"/absent",getuid(),getgid())==D::Missing);
    assert(symlink(dir.c_str(),link.c_str())==0);
    assert(inspectStorageDirectory(link,getuid(),getgid())==D::Invalid);
    assert(symlink(base.c_str(),nested.c_str())==0);
    assert(inspectStorageDirectory(nested+"/fpdata",getuid(),getgid())==D::Invalid);
    assert(inspectStorageDirectory(dir+"/../fpdata",getuid(),getgid())==D::Invalid);
    std::ofstream(file) << "test";
    assert(inspectStorageDirectory(dir,getuid(),getgid())==D::NonEmpty);
    assert(chmod(dir.c_str(),0755)==0);
    assert(inspectStorageDirectory(dir,getuid(),getgid())==D::Invalid);
    assert(chmod(dir.c_str(),0700)==0);
    assert(unlink(file.c_str())==0);
    assert(unlink(link.c_str())==0);
    assert(unlink(nested.c_str())==0);
    assert(rmdir(dir.c_str())==0);
    assert(rmdir(base.c_str())==0);
    std::cout << "Storage selection and directory validation: PASS\n";
}
