# Third-party notices

SpaComposer's original code and documentation are offered under Apache-2.0.
The license covers only material the contributors have the right to license.
Third-party packages, datasets, model weights, annotations, linked notebooks
and hosted services retain their own terms. The scientific packages mentioned
in Skills are installed separately by the user when needed.

## Runtime dependencies

- [OpenAI Python](https://github.com/openai/openai-python/blob/main/LICENSE) uses Apache-2.0.
- [OpenHands SDK and tools 1.66.0](https://github.com/OpenHands/software-agent-sdk/blob/v1.66.0/LICENSE) use MIT.
- [Pydantic](https://github.com/pydantic/pydantic/blob/main/LICENSE) uses MIT.

These dependencies are resolved by pip. SpaComposer does not vendor their
implementations. Check the license metadata of installed versions and their
transitive dependencies before redistributing an environment or container.

## Scientific references

Skill files link to upstream documentation and cite methods. Some show
illustrative wrapper calls. These calls describe the analysis contract and
require translation to the installed library's public API. The four scATAC
Skills refer to [SnapATAC2](https://github.com/scverse/SnapATAC2/blob/main/LICENSE).
Method citations in the Unit catalog identify the scientific literature.

The following three Skills provide independent input or output checks and
refer readers to the upstream tutorials for package-specific instructions.

| Skill | Upstream terms and usage |
|---|---|
| `celcomen_spatial_counterfactual` | [Celcomen](https://github.com/Teichlab/celcomen/blob/main/LICENSE), GPL-3.0. See the linked Xenium notebook for the original implementation. |
| `sccube_spatial_simulation` | [scCube](https://github.com/ZJUFanLab/scCube/blob/main/LICENSE), GPL-3.0. See the upstream API and notebooks. |
| `celloracle_tf_state_perturbation` | [CellOracle](https://github.com/morris-lab/CellOracle/blob/master/LICENSE) uses a modified Apache license limited to **non-commercial academic purposes**. Contact Morris lab for other uses. Check permissions for documentation and reference networks separately. |

The examples in `cpa_perturbation_response` and
`sctenifoldknk_virtual_knockout` use the respective public APIs. Their
upstream notices are reproduced below for attribution. Check the terms of
any additional documentation, tutorials and data you incorporate. These
notes do not grant additional permissions.

## [CPA](https://github.com/theislab/cpa/blob/main/LICENSE)

~~~text
BSD 3-Clause License

Copyright (c) 2023, Mohammad Lotfollahi, Theislab
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its
   contributors may be used to endorse or promote products derived from
   this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
~~~

## [scTenifoldpy](https://github.com/qwerty239qwe/scTenifoldpy/blob/master/LICENSE)

~~~text
MIT License

Copyright (c) 2021 qwerty239qwe

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
~~~
