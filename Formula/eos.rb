class Eos < Formula
  desc "CLI for managing ETC Eos Family Software release downloads"
  homepage "https://github.com/pedropipehitter/eos-cli"
  url "https://github.com/pedropipehitter/eos-cli/archive/refs/tags/v0.3.0.tar.gz"
  sha256 "d8b83506a36de33815cb87f26c41723a3792de5482de8efc2a475dcce85694e9"
  license "MIT"

  depends_on "gh"

  def install
    bin.install "bin/eos"
  end

  test do
    assert_match "eos ", shell_output("#{bin}/eos --help")

    ENV["EOS_HOME"] = testpath
    assert_match "no installed versions", shell_output("#{bin}/eos installed")
    (testpath/"versions/v1.2.3").mkpath
    assert_match "v1.2.3", shell_output("#{bin}/eos installed")
    system bin/"eos", "rm", "1.2.3"
    refute_path_exists testpath/"versions/v1.2.3"
  end
end
