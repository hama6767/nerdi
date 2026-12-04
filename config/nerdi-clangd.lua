return {
  {
    "neovim/nvim-lspconfig",
    opts = function(_, opts)
      if opts.servers.clangd == nil then
        opts.servers.clangd = {}
      end
    end,
  },
}
