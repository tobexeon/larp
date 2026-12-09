import io

p = 'C:/Users/xuruofan/Desktop/larp-src/crates/larp-shader/src/emit/lower.rs'
s = io.open(p, encoding='utf-8').read()

def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)

# 1. The test-only fields of the hoisted table base.
rep("""    #[cfg(test)]
    pub(super) user_rows: Vec<(i64, Option<V>)>,
    /// Bit n: immediate sampler n is used for comparisons.""",
    """    #[cfg(test)]
    pub(super) user_rows: Vec<(i64, Option<V>)>,
    /// For tests: the `LShr(_, 5)` ops the lowered IR has, how many the entry block makes
    /// of the hoisted table base's byte offset, and the byte offsets it shares.
    #[cfg(test)]
    pub(super) table_lshr5: usize,
    #[cfg(test)]
    pub(super) entry_base_lshr5: usize,
    #[cfg(test)]
    pub(super) shared_base_offsets: Vec<u32>,
    /// Bit n: immediate sampler n is used for comparisons.""")

# 2. The stats, computed on the post-optimisation IR as the tests below read them.
rep("""        let user_rows = self.user_data.map_or_else(Vec::new, |h| self.s.m.cbuffer_rows(h));
        let dxil = {""",
    """        let user_rows = self.user_data.map_or_else(Vec::new, |h| self.s.m.cbuffer_rows(h));
        #[cfg(test)]
        let (table_lshr5, entry_base_lshr5, shared_base_offsets) = {
            // Run the exact module optimisation pass that `finish()` executes so the
            // stats below inspect the post-optimisation IR (`finish()` re-running on an
            // already-optimised module is idempotent).
            let passes = super::shader_opt() & super::bitcode::opt::MODULE;
            if passes != 0 {
                self.s.m.optimise(passes);
            }
            let table_handle = self
                .s
                .root_srvs
                .iter()
                .find(|r| r.0 == super::shader::SLOT_TABLES)
                .map(|&(_, h)| h);
            let lshr5 = self.s.m.bin_const_count(Bin::LShr, 5);
            let (entry_lshr, offs) = self.table_byte_bases.values().fold(
                (0usize, Vec::new()),
                |(acc_lshr, mut acc_offs), &base_byte| {
                    let (lshr, o) = self.s.m.entry_table_base_stats(base_byte, table_handle);
                    acc_offs.extend(o);
                    acc_offs.sort_unstable();
                    acc_offs.dedup();
                    (acc_lshr + lshr, acc_offs)
                },
            );
            (lshr5, entry_lshr, offs)
        };
        let dxil = {""")

# 3. Their place in the struct.
rep("""            #[cfg(test)]
            user_rows,
            wave_size,""",
    """            #[cfg(test)]
            user_rows,
            #[cfg(test)]
            table_lshr5,
            #[cfg(test)]
            entry_base_lshr5,
            #[cfg(test)]
            shared_base_offsets,
            wave_size,""")

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('restored the hoisted-base stats')
