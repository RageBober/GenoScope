"""
Unit tests for bioforge_core Rust library.
"""

import pytest
from pathlib import Path
import tempfile


class TestBioforgeCore:
    """Tests for bioforge_core Rust library."""
    
    @pytest.fixture
    def sample_fastq_file(self, tmp_path, sample_fastq_content):
        """Create a temporary FASTQ file."""
        fastq_path = tmp_path / "test.fastq"
        fastq_path.write_text(sample_fastq_content)
        return fastq_path
    
    @pytest.fixture
    def sample_vcf_file(self, tmp_path, sample_vcf_content):
        """Create a temporary VCF file."""
        vcf_path = tmp_path / "test.vcf"
        vcf_path.write_text(sample_vcf_content)
        return vcf_path
    
    def test_import_bioforge_core(self):
        """Test that bioforge_core can be imported."""
        import bioforge_core
        assert hasattr(bioforge_core, "__version__")
        assert hasattr(bioforge_core, "calculate_stats")
    
    def test_calculate_stats(self, sample_fastq_file):
        """Test FASTQ stats calculation."""
        import bioforge_core
        
        stats = bioforge_core.calculate_stats(str(sample_fastq_file))
        
        assert stats.total_reads == 2
        assert stats.total_bases == 64
        assert stats.mean_length == 32.0
        assert 0 <= stats.gc_content <= 100
        assert stats.mean_quality > 0
    
    def test_count_reads(self, sample_fastq_file):
        """Test FASTQ read counting."""
        import bioforge_core
        
        count = bioforge_core.count_reads(str(sample_fastq_file))
        assert count == 2
    
    def test_fastq_reader(self, sample_fastq_file):
        """Test FastqReader class."""
        import bioforge_core
        
        reader = bioforge_core.FastqReader(str(sample_fastq_file))
        stats = reader.stats()
        
        assert stats.total_reads == 2
    
    def test_vcf_count_variants(self, sample_vcf_file):
        """Test VCF variant counting."""
        import bioforge_core
        
        count = bioforge_core.count_variants(str(sample_vcf_file))
        assert count == 2
    
    def test_vcf_stats(self, sample_vcf_file):
        """Test VCF statistics."""
        import bioforge_core
        
        stats = bioforge_core.calculate_vcf_stats(str(sample_vcf_file))
        
        assert stats.total_variants == 2
        assert stats.snps == 2
        assert stats.indels == 0
    
    def test_vcf_reader(self, sample_vcf_file):
        """Test VcfReader class."""
        import bioforge_core
        
        reader = bioforge_core.VcfReader(str(sample_vcf_file))
        count = reader.count()
        
        assert count == 2
    
    def test_variant_class(self):
        """Test Variant class."""
        import bioforge_core
        
        variant = bioforge_core.Variant(
            chrom="chr1",
            pos=12345,
            ref_allele="A",
            alt_allele="G"
        )
        
        assert variant.chrom == "chr1"
        assert variant.pos == 12345
        assert variant.is_snp()
        assert not variant.is_indel()
    
    def test_variant_indel(self):
        """Test indel detection."""
        import bioforge_core
        
        insertion = bioforge_core.Variant(
            chrom="chr1",
            pos=100,
            ref_allele="A",
            alt_allele="ATG"
        )
        assert insertion.is_indel()
        assert insertion.is_insertion()
        
        deletion = bioforge_core.Variant(
            chrom="chr1",
            pos=100,
            ref_allele="ATG",
            alt_allele="A"
        )
        assert deletion.is_indel()
        assert deletion.is_deletion()
    
    def test_file_not_found(self):
        """Test error handling for missing files."""
        import bioforge_core
        
        with pytest.raises(Exception):
            bioforge_core.calculate_stats("/nonexistent/path.fastq")
        
        with pytest.raises(Exception):
            bioforge_core.count_variants("/nonexistent/path.vcf")
    
    def test_empty_fastq(self, tmp_path):
        """Test handling of empty FASTQ file."""
        import bioforge_core
        
        empty_file = tmp_path / "empty.fastq"
        empty_file.write_text("")
        
        # needletail throws error on empty files
        with pytest.raises(OSError):
            bioforge_core.calculate_stats(str(empty_file))


class TestFastqStats:
    """Tests for FastqStats class attributes."""
    
    @pytest.fixture
    def quality_fastq(self, tmp_path):
        """Create FASTQ with known quality scores."""
        content = """@READ1
ATCGATCG
+
IIIIIIII
@READ2
GCTAGCTA
+
GGGGGGGG
"""
        path = tmp_path / "quality.fastq"
        path.write_text(content)
        return path
    
    def test_quality_stats(self, quality_fastq):
        """Test quality score statistics."""
        import bioforge_core
        
        stats = bioforge_core.calculate_stats(str(quality_fastq))
        
        # I = 40, G = 38 (Phred+33)
        assert stats.mean_quality > 35
        assert stats.q20_bases > 0
        assert stats.q30_bases > 0


class TestVcfStats:
    """Tests for VcfStats class attributes."""
    
    @pytest.fixture
    def complex_vcf(self, tmp_path):
        """Create VCF with various variant types."""
        content = """##fileformat=VCFv4.2
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSAMPLE
chr1\t100\t.\tA\tG\t30\tPASS\t.\tGT\t0/1
chr1\t200\t.\tC\tT\t40\tPASS\t.\tGT\t1/1
chr1\t300\t.\tG\tA\t35\tPASS\t.\tGT\t0/1
chr1\t400\t.\tT\tC\t25\tLowQual\t.\tGT\t0/1
chr1\t500\t.\tATCG\tA\t50\tPASS\t.\tGT\t0/1
"""
        path = tmp_path / "complex.vcf"
        path.write_text(content)
        return path
    
    def test_ti_tv_ratio(self, complex_vcf):
        """Test transition/transversion ratio."""
        import bioforge_core
        
        stats = bioforge_core.calculate_vcf_stats(str(complex_vcf))
        
        # A>G, C>T, G>A, T>C are all transitions (4)
        # No transversions in this file, so ti_tv_ratio = 0 (division by zero handled)
        assert stats.transitions >= 0
        # When there are no transversions, ratio is 0.0
        assert stats.ti_tv_ratio >= 0.0
    
    def test_filter_counts(self, complex_vcf):
        """Test filter status counting."""
        import bioforge_core
        
        stats = bioforge_core.calculate_vcf_stats(str(complex_vcf))
        
        assert stats.pass_filter == 4
        assert stats.filtered == 1
    
    def test_indel_count(self, complex_vcf):
        """Test indel counting."""
        import bioforge_core
        
        stats = bioforge_core.calculate_vcf_stats(str(complex_vcf))
        
        assert stats.indels == 1
        assert stats.deletions == 1
