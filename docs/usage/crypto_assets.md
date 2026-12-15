# Cryptographic assets

A Cryptography Bill of Materials (CBOM) lists the cryptographic assets of a software, like algorithms, certificates, keys and protocols. CBOMs are part of [CycloneDX](https://cyclonedx.org/capabilities/cbom/) since version 1.6.

## Importing cryptographic assets

Cryptographic assets are enabled by default. They can be disabled with `Enable crypto assets` in the `Features` section of the [Settings](../getting_started/configuration.md#administration-in-secobserve). While they are disabled, no cryptographic assets are imported and the tab `Crypto Assets` is hidden. Assets imported before stay in the database.

Cryptographic assets are imported together with license components, when a CycloneDX file is uploaded as an SBOM (see [Upload SBOMs](upload_sbom.md)). Uploading a CycloneDX file with vulnerabilities (see [Import observations](import_observations.md)) doesn't import cryptographic assets. All components with the type `cryptographic-asset` are imported as cryptographic assets. They are not imported as license components and are not evaluated by license policies. The `value` of related crypto material is not imported, because it can contain secrets like private keys or passwords.

Cryptographic assets have no version, so assets are identified by their name together with their `cryptoProperties`. Two keys with the same name but different fingerprints are therefore different assets. References to other assets (see below) are left out, because some tools generate new `bom-ref`s for each scan. Lifecycle states and dates (`state`, `certificateState`, `activationDate`, `updateDate`, `deactivationDate`, `revocationDate` and `destructionDate`) are left out as well, so that e.g. a revoked key stays the same asset and is updated. If the same asset is found in several places, it is stored only once, with all of its locations.

When a file is uploaded again for the same product, branch / version, service and filename, new assets are added, changed assets are updated and assets that are no longer in the file are deleted.

## Showing cryptographic assets

The tab `Crypto Assets` in the Product view lists the cryptographic assets of the product. It is only shown if the product has cryptographic assets. Columns without a value in any row of the page are hidden. For each asset, the list shows:

* **Asset type:** `Algorithm`, `Certificate`, `Protocol` or `Related crypto material` (e.g. keys)
* **Material type:** The type of related crypto material, e.g. `Public key`, `Private key` or `Secret key`
* **Algorithm:** The algorithm referenced by a certificate or key
* **Primitive:** The cryptographic primitive of an algorithm, e.g. `Signature`, `Block cipher` or `Key encapsulation mechanism`
* **Algorithm family:** The family of an algorithm, e.g. `AES`, `RSASSA-PSS` or `ML-KEM` (only in CycloneDX 1.7)
* **Key size:** The size of a key
* **Quantum level:** The NIST post-quantum security category from 1 to 6, `0` means that the asset is not quantum-safe. Keys and certificates without their own level get the level of their algorithm.
* **Not valid after:** The end of the validity of a certificate or the expiration date of a key

Filtering for the quantum level `0 (not quantum-safe)` shows all algorithms, keys and certificates that have to be migrated to post-quantum cryptography.

The entry `Crypto Assets` in the navigation lists the cryptographic assets of all products the user is allowed to see, with filters for name, asset type, material type, product, product group, branch / version, algorithm, quantum level, provided by component and used by component. Columns without a value in any row of the page are hidden. It shows, for example, in which products a certain certificate is used. The entry is only shown if the user can see at least one cryptographic asset.

After clicking on an entry, the details of the asset are shown, including its locations and all of its `cryptoProperties`.

Users with the role `Maintainer` or `Owner` can select assets in the `Crypto Assets` tab of a product and delete them. Assets that are still in the uploaded file are created again with the next import.

## Relations between cryptographic assets

Cryptographic assets reference each other, for example a certificate references its signature algorithm and its public key. SecObserve reads these references from `relatedCryptographicAssets` (CycloneDX 1.7), from the fields `signatureAlgorithmRef`, `subjectPublicKeyRef`, `algorithmRef`, `cryptoRefArray` and `cipherSuites` (CycloneDX 1.6), and from `ikev2TransformTypes` and `securedBy` (both versions). An entry in `dependencies` with a `dependsOn` from one cryptographic asset to another is a reference as well. References to assets that are not in the same file are ignored.

The details of an asset show two lists:

* **Uses:** The assets this asset references, e.g. the algorithm of a key.
* **Used by:** The assets that reference this asset, e.g. all keys and certificates using a weak algorithm.

## Relations to other components

The `dependencies` of a CBOM can also connect cryptographic assets with other components, like libraries or operating system packages:

* **Provides:** An entry with `provides` lists the cryptographic assets a component provides, e.g. the certificates of a CA bundle or the algorithms a crypto library implements.
* **Uses:** An entry with `dependsOn` from a component to a cryptographic asset means that the component uses the asset, e.g. an HTTP library that verifies TLS connections with these certificates.

These relations are stored with the [license components](license_management.md) of the same file, so they are only imported when license management is enabled. Relations to components that are not in the same file are ignored.

The details of a cryptographic asset show the components in the lists **Provided by components** and **Used by components**. The details of a license component show the cryptographic assets in the lists **Provides crypto assets** and **Uses crypto assets**. The filters `Provided by component` and `Used by component` of the crypto asset lists show the assets that a component provides or uses, and the exports of the crypto assets have the columns `Provided by components` and `Used by components`.

Crypto Assets can be exported to Excel or CSV and saved as reports, see [Exports and reports](exports_reports.md).
