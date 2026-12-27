package cn.smartresume.resume;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.List;

public record Content(@NotNull @Valid Basics basics,@NotNull @Valid Education education,
        @NotNull @Size(max=100) List<@NotBlank @Size(max=80) String> skills,
        @NotNull @Size(max=50) List<@NotNull @Valid Entry> projects,
        @NotNull @Size(max=50) List<@NotNull @Valid Entry> experiences,boolean freshGraduate) {
    public record Basics(@NotBlank @Size(max=80) String name,@NotNull @Email @Size(max=254) String email,
        @NotNull @Pattern(regexp="([+0-9][0-9() -]{5,24})?") String phone,@NotNull @Size(max=64) String city,
        @NotBlank @Size(max=128) String role,@NotNull @Size(max=5000) String summary) {}
    private static final String MONTH="([0-9]{4}-(0[1-9]|1[0-2]))?";
    public record Education(@NotNull @Size(max=128) String school,@NotNull @Size(max=128) String major,
        @NotNull @Size(max=64) String degree,@NotNull @Pattern(regexp=MONTH) String from,@NotNull @Pattern(regexp=MONTH) String to) {}
    public record Entry(@NotBlank @Size(max=100) String id,@NotBlank @Size(max=200) String title,
        @NotNull @Size(max=200) String subtitle,@NotNull @Pattern(regexp=MONTH) String from,
        @NotNull @Pattern(regexp=MONTH) String to,@NotNull @Size(max=10000) String description,@Pattern(regexp="formal|intern") String type) {}
    public void check() {
        dates(education.from,education.to);
        for (var entries:List.of(projects,experiences)) {
            var ids=new java.util.HashSet<String>();
            for (var e:entries) {
                cn.smartresume.common.Problem.require(ids.add(e.id));
                dates(e.from,e.to);
            }
        }
    }
    private static void dates(String from,String to) {
        cn.smartresume.common.Problem.require(to.isEmpty() || from.compareTo(to)<=0);
    }
    static Content blank() {
        return new Content(new Basics("","","","","",""),new Education("","","","",""),List.of(),List.of(),List.of(),false);
    }
}
